import pytest
from langchain_core.documents import Document
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
from ollama import ResponseError

from fastapi_doctutor import rag


def test_citations_resolve_to_the_original_numbers_and_ignore_code():
    sections = [Document(page_content="First"), Document(page_content="Second")]
    answer = "Nguồn [2] và ví dụ `items[1]`. Nhắc lại [2].\n\n~~~python\narray[1]\n~~~"
    assert rag.cited_passages(answer, sections) == [(2, sections[1])]


@pytest.mark.parametrize(
    ("answer", "citations"), [(None, []), ("Có thể làm vậy.", []), ("Có thể làm vậy.", [1, 9])]
)
def test_answer_without_resolvable_citations_reports_insufficient_evidence(
    monkeypatch, answer, citations
):
    payload = rag.ModelAnswer(answer=answer, code=None, citations=citations).model_dump_json()
    model = RunnableLambda(lambda _: AIMessage(content=payload))
    monkeypatch.setattr(rag, "ChatOllama", lambda **_: model)
    sections = [Document(page_content="FastAPI query parameters")]

    assert rag.answer_question("Câu hỏi", sections, "http://localhost") == (
        rag.INSUFFICIENT_EVIDENCE
    )


@pytest.mark.parametrize("question", [
    "Dùng StaticFiles thế nào?",
    "Viết file Python dùng StaticFiles để phục vụ ảnh.",
])
def test_declines_named_api_absent_from_the_passages_before_calling_ollama(monkeypatch, question):
    def unexpected_call(**_):
        pytest.fail("Ollama should not be called when the requested API has no evidence")

    monkeypatch.setattr(rag, "ChatOllama", unexpected_call)
    sections = [Document(page_content="FastAPI and StaticFilesExample are separate classes.")]
    answer = rag.answer_question(question, sections, "http://localhost")

    assert answer == rag.INSUFFICIENT_EVIDENCE


def test_keeps_supported_named_api_available(monkeypatch):
    payload = rag.ModelAnswer(
        answer="Dùng raise để trả lỗi HTTP.", code=None, citations=[1]
    ).model_dump_json()
    model = RunnableLambda(lambda _: AIMessage(content=payload))
    monkeypatch.setattr(rag, "ChatOllama", lambda **_: model)
    sections = [Document(page_content="Raise HTTPException to return errors.")]
    answer = rag.answer_question("Dùng HTTPException thế nào?", sections, "http://localhost")

    assert rag.cited_passages(answer, sections) == [(1, sections[0])]


def test_code_request_can_define_its_own_pydantic_type():
    question = "Viết file Python. Tạo model ProductInput rồi dùng ProductInput làm request body."
    sections = [Document(page_content="Declare a BaseModel as a body parameter.")]
    assert not rag._missing_named_api(question, sections)


def test_missing_chat_model_names_the_pull_command(monkeypatch):
    def invoke(_):
        raise ResponseError("model not found", status_code=404)

    monkeypatch.setattr(rag, "ChatOllama", lambda **_: RunnableLambda(invoke))
    with pytest.raises(ValueError, match=f"ollama pull {rag.CHAT_MODEL}"):
        rag.answer_question("Câu hỏi", [Document(page_content="Source")], "http://localhost")


def test_repairs_code_once_and_renders_only_the_validated_example(monkeypatch):
    messages_seen = []
    replies = iter([
        rag.ModelAnswer(answer="Giải thích", code='@app.get("/catalog"', citations=[1]),
        rag.ModelAnswer(
            answer="Giải thích",
            code='from fastapi import FastAPI\napp = FastAPI()\n@app.get("/catalog")\ndef catalog():\n    return {}',
            citations=[1],
        ),
    ])

    def invoke(messages):
        messages_seen.append(messages)
        return AIMessage(content=next(replies).model_dump_json())

    monkeypatch.setattr(rag, "ChatOllama", lambda **_: RunnableLambda(invoke))
    sections = [Document(page_content="FastAPI query parameters")]
    answer = rag.answer_question("Viết file Python cho GET /catalog", sections, "http://localhost")

    assert len(messages_seen) == 2
    assert "Lỗi cú pháp" in messages_seen[1][-1].content
    assert '@app.get("/catalog")' in answer
    assert '@app.get("/catalog"\n' not in answer
    assert rag.cited_passages(answer, sections) == [(1, sections[0])]


@pytest.mark.parametrize(
    ("code", "shown"),
    [
        ("from fastapi import FastAPI\napp = FastAPI()", True),
        ("app = FastAPI()", False),
    ],
)
def test_explanation_returns_after_validating_optional_code(code, shown):
    sections = [Document(page_content="Create a FastAPI instance to start the application.")]
    responses = iter([AIMessage(content=rag.ModelAnswer(
        answer="Tạo một đối tượng FastAPI để khởi tạo ứng dụng.", code=code, citations=[1],
    ).model_dump_json())])

    answer = rag.generate_answer("FastAPI được khởi tạo thế nào?", sections, lambda _: next(responses))

    assert answer.startswith("Tạo một đối tượng FastAPI để khởi tạo ứng dụng.")
    assert rag.cited_passages(answer, sections) == [(1, sections[0])]
    assert bool(rag.PYTHON_EXAMPLE.search(answer)) is shown
    if not shown:
        assert code not in answer


def test_explanation_can_retry_an_unreadable_model_response():
    sections = [Document(page_content="Create a FastAPI instance to start the application.")]
    responses = iter([
        AIMessage(content="{"),
        AIMessage(content=rag.ModelAnswer(
            answer="Tạo một đối tượng FastAPI để khởi tạo ứng dụng.", code=None, citations=[1],
        ).model_dump_json()),
    ])

    answer = rag.generate_answer("FastAPI được khởi tạo thế nào?", sections, lambda _: next(responses))

    assert rag.cited_passages(answer, sections) == [(1, sections[0])]


def test_withholds_code_after_failed_repair(monkeypatch):
    invocations = []

    def invoke(messages):
        invocations.append(messages)
        return AIMessage(content=rag.ModelAnswer(
            answer="Hàm có thể dùng Depends.",
            code="def route(commons: MissingDep):\n    return commons",
            citations=[1],
        ).model_dump_json())

    monkeypatch.setattr(rag, "ChatOllama", lambda **_: RunnableLambda(invoke))
    answer = rag.answer_question(
        "Cho ví dụ Python", [Document(page_content="Dependencies")], "http://localhost"
    )

    assert len(invocations) == 2
    assert "MissingDep" in invocations[1][-1].content
    assert rag.UNVERIFIED_EXAMPLE in answer
    assert "def route" not in answer
