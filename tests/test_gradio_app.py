import json
from threading import Event
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from langchain_core.embeddings import FakeEmbeddings

pytest.importorskip("gradio")

from fastapi_doctutor import runtime
from fastapi_doctutor.corpus import FASTAPI_VERSION
from fastapi_doctutor.lessons import LESSONS
from fastapi_doctutor.portable import CORPUS_FILE
from fastapi_doctutor.uploads import UploadLibrary
from gradio_app import AI_TIMEOUT, AI_UNAVAILABLE, CORPUS_UNAVAILABLE, DocTutor, create_app


@pytest.fixture
def tutor(tmp_path):
    (tmp_path / CORPUS_FILE).write_text(json.dumps({
        "fastapi_version": FASTAPI_VERSION,
        "passages": [
            {"page_content": f"FastAPI tutorial for {key}. Reference {lesson.source}.", "metadata": {
                "section_id": lesson.source, "topic": key, "title": key, "source_url": f"https://example.com/{key}",
            }} for key, lesson in LESSONS.items()
        ],
    }), encoding="utf-8")
    return DocTutor(tmp_path)


def test_gradio_cpu_lookup_and_sample_do_not_enter_ai_queue(tutor):
    demo = create_app(tutor)
    with TestClient(demo.app) as client:
        dependencies = client.get("/config").json()["dependencies"]
        assert any(dep["api_name"] == "lookup" and dep["queue"] is False for dep in dependencies)
        assert any(dep["api_name"] == "ask" and dep["queue"] is True for dep in dependencies)
        assert all(dep["api_name"] not in ("evaluate", "rank_batch") for dep in dependencies)
        result = client.post("/gradio_api/run/lookup", json={"data": ["request-files", "request-files"]})
        result.raise_for_status()
        assert "https://example.com/request-files" in result.json()["data"][0]
        sample = client.post("/gradio_api/run/lesson", json={"data": ["request-files"]})
        sample.raise_for_status()
        assert "UploadFile" in sample.json()["data"][1]
    ask = next(fn.fn for fn in demo.fns.values() if fn.api_name == "ask")
    assert ask("DocTutor có tìm được UploadFile không?", "request-files")[0] == AI_UNAVAILABLE


def test_lookup_renders_mkdocs_markup_without_changing_the_passage(tutor):
    section = tutor.sections[LESSONS["testing"].source]
    base = "https://github.com/fastapi/fastapi/blob/0.128.0/docs/en/docs/"
    section.metadata.update(title="Using `TestClient`", source_url=base + "tutorial/testing.md#L9")
    content = (
        "FastAPI TestClient\n\n/// info\n\n"
        "Use a [virtual environment](../virtual-environments.md){.internal-link target=_blank}.\n\n"
        "```console\n$ pip install httpx\n```\n\n///\n\n"
        '~~~python\ntext = """\n/// info\n[example](sample.md){.internal-link target=_blank}\n///\n"""\n~~~'
    )
    section.page_content = content
    with TestClient(create_app(tutor).app) as client:
        result = client.post("/gradio_api/run/lookup", json={"data": ["TestClient", "testing"]})
        result.raise_for_status()
    excerpt = result.json()["data"][0]
    assert f"### [Using `TestClient`]({base}tutorial/testing.md#L9)" in excerpt
    prose, _, code = excerpt.partition("~~~python")
    assert "**Info**" in prose and "```console\n$ pip install httpx\n```" in prose
    assert f"[virtual environment]({base}virtual-environments.md)" in prose
    assert "///" not in prose and "{.internal-link" not in prose
    assert code == content.partition("~~~python")[2]
    assert section.page_content == content


def test_timeout_leaves_cpu_lookup_available(tutor, monkeypatch):
    def handle_timeout(question, topic):
        raise TimeoutError

    monkeypatch.setattr(tutor, "ask", handle_timeout)
    monkeypatch.setattr(tutor, "ollama_store", object())
    demo = create_app(tutor)
    ask = next(fn.fn for fn in demo.fns.values() if fn.api_name == "ask")
    assert ask("UploadFile hoạt động thế nào?", "request-files")[0] == AI_TIMEOUT
    assert "https://example.com/request-files" in tutor.lookup("request-files", "request-files")


def test_ollama_routes_index_and_generation_to_their_configured_servers(tutor, tmp_path, monkeypatch):
    cpu = "http://127.0.0.1:11456"
    gpu = "http://127.0.0.1:11457"
    monkeypatch.setenv("OLLAMA_HOST", cpu)
    monkeypatch.delenv("DOCTUTOR_OLLAMA_EMBED_URL", raising=False)
    monkeypatch.delenv("DOCTUTOR_OLLAMA_GENERATE_URL", raising=False)
    assert runtime.ollama_urls() == (cpu, cpu)
    monkeypatch.setenv("DOCTUTOR_OLLAMA_GENERATE_URL", gpu)
    docs = list(tutor.sections.values())
    store = Mock()
    store.get.return_value = {
        "documents": [doc.page_content for doc in docs],
        "metadatas": [doc.metadata for doc in docs],
    }
    index = Mock(return_value=store)
    answer = Mock(side_effect=ConnectionError)
    monkeypatch.setattr(runtime, "open_index", index)
    monkeypatch.setattr(runtime, "answer_question", answer)
    monkeypatch.setattr(tutor, "retrieve", Mock(return_value=docs[:1]))
    tutor.load_ollama(tmp_path, *runtime.ollama_urls())
    index.assert_called_once_with(tmp_path, cpu, timeout=15)

    demo = create_app(tutor)
    ask = next(fn.fn for fn in demo.fns.values() if fn.api_name == "ask")
    assert ask("UploadFile hoạt động thế nào?", "request-files")[0] == AI_UNAVAILABLE
    assert answer.call_args.args[2] == gpu
    assert "https://example.com/request-files" in tutor.lookup("request-files", "request-files")
    assert "UploadFile" in tutor.lesson("request-files")[1]


def test_broken_ollama_index_keeps_corpus_and_lessons_available(tutor, tmp_path):
    (tmp_path / "index.json").write_text("{", encoding="utf-8")
    with pytest.raises(ValueError):
        tutor.load_ollama(tmp_path, "http://127.0.0.1:11456")
    demo = create_app(tutor)
    ask = next(fn.fn for fn in demo.fns.values() if fn.api_name == "ask")
    assert ask("UploadFile hoạt động thế nào?", "request-files")[0] == AI_UNAVAILABLE
    assert "https://example.com/request-files" in tutor.lookup("request-files", "request-files")
    assert "UploadFile" in tutor.lesson("request-files")[1]


def test_full_ai_queue_still_serves_lookup_and_lesson(tutor, monkeypatch):
    started, release = Event(), Event()

    def hold_ai(question, topic):
        started.set()
        release.wait(10)
        raise TimeoutError

    monkeypatch.setattr(tutor, "ask", hold_ai)
    monkeypatch.setattr(tutor, "ollama_store", object())
    demo = create_app(tutor)
    ask = next(fn for fn in demo.fns.values() if fn.api_name == "ask")
    with TestClient(demo.app) as client:
        client.get("/gradio_api/startup-events").raise_for_status()

        def enqueue(number):
            return client.post("/gradio_api/queue/join", json={
                "data": ["UploadFile", "request-files"], "fn_index": ask._id, "session_hash": f"test-{number}",
            })

        try:
            assert enqueue(0).status_code == 200
            assert started.wait(5)
            for number in range(1, 7):
                assert enqueue(number).status_code == 200
            full = enqueue(7)
            assert full.status_code == 503 and "Queue is full" in full.json()["detail"]
            result = client.post("/gradio_api/run/lookup", json={"data": ["request-files", "request-files"]})
            assert "https://example.com/request-files" in result.json()["data"][0]
            lesson = client.post("/gradio_api/run/lesson", json={"data": ["request-files"]})
            assert "UploadFile" in lesson.json()["data"][1]
        finally:
            release.set()


def test_corrupt_corpus_reports_unavailable(tmp_path):
    (tmp_path / CORPUS_FILE).write_text("{", encoding="utf-8")
    demo = create_app(DocTutor(tmp_path))
    with TestClient(demo.app) as client:
        response = client.post("/gradio_api/run/lookup", json={"data": ["UploadFile", "all"]})
        response.raise_for_status()
        assert response.json()["data"] == [CORPUS_UNAVAILABLE]


def test_upload_tab_wires_file_answer_and_source(tutor, tmp_path):
    pytest.importorskip("bs4")
    library = UploadLibrary(tmp_path / "uploads", FakeEmbeddings(size=8), lambda *_: '{"answer":"42 đồng","citations":[1]}')
    path = tmp_path / "policy.html"
    path.write_text("<h1>Phụ cấp</h1><p>Mức phụ cấp là 42 đồng.</p>", encoding="utf-8")
    demo = create_app(tutor, uploads=library)
    endpoints = {fn.api_name: fn.fn for fn in demo.fns.values() if fn.api_name}
    status, choices, _ = endpoints["upload_documents"]([str(path)])
    assert "Đã lập chỉ mục" in status
    assert choices["choices"] == [("policy.html", "policy.html")]
    answer, citations, excerpt = endpoints["ask_documents"]("Phụ cấp là bao nhiêu?")
    assert answer == "42 đồng"
    assert citations["choices"][0][0] == "1. policy.html · Phụ cấp"
    assert endpoints["document_source"](citations["value"]) == excerpt == "Mức phụ cấp là 42 đồng."
    endpoints["delete_document"]("policy.html")
    assert endpoints["document_source"](citations["value"]) == ""
    assert "https://example.com/request-files" in endpoints["lookup"]("request-files", "request-files")
