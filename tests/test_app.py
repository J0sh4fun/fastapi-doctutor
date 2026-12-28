from pathlib import Path
from unittest.mock import Mock

import pytest
from langchain_core.documents import Document
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
from streamlit.testing.v1 import AppTest

from fastapi_doctutor import rag

SOURCE_URL = "https://github.com/fastapi/fastapi/blob/0.128.0/docs/en/docs/tutorial/query-params.md#L60"
APP_PATH = Path(__file__).resolve().parents[1] / "app.py"


def test_chat_renders_the_cited_passage_and_keeps_history(monkeypatch):
    unused = Document(
        page_content="Uncited passage",
        metadata={"title": "Uncited title", "source_url": "https://example.com/unused"},
    )
    cited = Document(
        page_content="Optional query parameters can default to None.",
        metadata={"title": "Optional parameters", "source_url": SOURCE_URL},
    )
    store = Mock()
    store.similarity_search.return_value = [unused, cited]
    monkeypatch.setattr(rag, "open_index", lambda *_: store)
    answer = Mock(return_value="Đặt giá trị mặc định là `None` [2].")
    monkeypatch.setattr(rag, "answer_question", answer)
    app = AppTest.from_file(APP_PATH).run()

    app.chat_input[0].set_value("Khai báo q tùy chọn thế nào?").run()
    assert not app.exception
    assert any(SOURCE_URL in item.value for item in app.markdown)
    assert any(cited.page_content in item.value for item in app.markdown)
    assert all("example.com/unused" not in item.value for item in app.markdown)
    assert len(app.chat_message) == 2

    app.run()
    assert len(app.chat_message) == 2
    assert answer.call_count == 1


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (ConnectionError("offline"), "Không kết nối được với Ollama"),
        (ValueError("Thiếu mô hình test-model."), "Thiếu mô hình test-model"),
    ],
)
def test_chat_shows_a_recoverable_ollama_error(monkeypatch, error, message):
    monkeypatch.setattr(rag, "open_index", Mock(side_effect=error))
    app = AppTest.from_file(APP_PATH).run()
    app.chat_input[0].set_value("Depends dùng thế nào?").run()

    assert not app.exception
    assert message in app.error[0].value
    assert app.chat_input


def test_chat_displays_checked_code_with_a_structured_citation(monkeypatch):
    passage = Document(
        page_content="Optional query parameters can default to None.",
        metadata={
            "section_id": "query#optional",
            "title": "Optional parameters",
            "source_url": SOURCE_URL,
        },
    )
    store = Mock()
    store.similarity_search.return_value = [passage]
    store.get.return_value = {
        "documents": [passage.page_content],
        "metadatas": [passage.metadata],
    }
    monkeypatch.setattr(rag, "open_index", lambda *_: store)
    example = 'from fastapi import FastAPI\napp = FastAPI()\n@app.get("/demo")\ndef demo(q: str | None = None):\n    return {"q": q}'
    response = rag.ModelAnswer(
        answer="Khai báo giá trị mặc định là None.", code=example, citations=[1]
    ).model_dump_json()
    monkeypatch.setattr(rag, "ChatOllama", lambda **_: RunnableLambda(
        lambda _: AIMessage(content=response)
    ))
    app = AppTest.from_file(APP_PATH).run()
    app.chat_input[0].set_value("Viết file Python cho GET /demo với q tùy chọn.").run()

    assert not app.exception
    assert app.code[0].value == example
    assert any(SOURCE_URL in item.value for item in app.markdown)


def test_chat_uses_the_selected_topic_and_can_return_to_all(monkeypatch):
    store = Mock()
    store.similarity_search.return_value = []
    monkeypatch.setattr(rag, "open_index", lambda *_: store)
    app = AppTest.from_file(APP_PATH).run()
    assert app.selectbox[0].value == "all"

    app.selectbox[0].set_value("body").run()
    app.chat_input[0].set_value("Request body dùng thế nào?").run()
    assert not app.exception
    assert store.similarity_search.call_args.kwargs["filter"] == {"topic": "body"}

    app.selectbox[0].set_value("all").run()
    app.chat_input[0].set_value("Kết hợp path parameter và request body thế nào?").run()
    assert not app.exception
    assert "filter" not in store.similarity_search.call_args.kwargs
