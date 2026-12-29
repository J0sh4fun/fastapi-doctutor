import json

import pytest
from fastapi.testclient import TestClient

pytest.importorskip("gradio")

from fastapi_doctutor.corpus import FASTAPI_VERSION
from fastapi_doctutor.lessons import LESSONS
from fastapi_doctutor.portable import CORPUS_FILE
from gradio_app import AI_UNAVAILABLE, DocTutor, create_app


def test_gradio_cpu_lookup_and_sample_do_not_enter_ai_queue(tmp_path):
    (tmp_path / CORPUS_FILE).write_text(json.dumps({
        "fastapi_version": FASTAPI_VERSION,
        "passages": [
            {"page_content": f"FastAPI tutorial for {key}. Reference {lesson.source}.", "metadata": {
                "section_id": lesson.source, "topic": key, "title": key, "source_url": f"https://example.com/{key}",
            }} for key, lesson in LESSONS.items()
        ],
    }), encoding="utf-8")
    demo = create_app(DocTutor(tmp_path))
    with TestClient(demo.app) as client:
        dependencies = client.get("/config").json()["dependencies"]
        assert any(dep["api_name"] == "lookup" and dep["queue"] is False for dep in dependencies)
        assert any(dep["api_name"] == "ask" and dep["queue"] is True for dep in dependencies)
        result = client.post("/gradio_api/run/lookup", json={"data": ["request-files", "request-files"]})
        result.raise_for_status()
        assert "https://example.com/request-files" in result.json()["data"][0]
        sample = client.post("/gradio_api/run/lesson", json={"data": ["request-files"]})
        sample.raise_for_status()
        assert "UploadFile" in sample.json()["data"][1]
    ask = next(fn.fn for fn in demo.fns.values() if fn.api_name == "ask")
    assert ask("DocTutor có tìm được UploadFile không?", "request-files")[0] == AI_UNAVAILABLE
