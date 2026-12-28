"""Local Streamlit interface for FastAPI DocTutor."""

import os
from dataclasses import dataclass, field
from pathlib import Path

import httpx
import streamlit as st
from chromadb.errors import ChromaError
from langchain_core.documents import Document
from ollama import ResponseError

from fastapi_doctutor.corpus import FASTAPI_VERSION, TOPICS
from fastapi_doctutor.rag import (
    DEFAULT_OLLAMA_URL,
    PYTHON_EXAMPLE,
    answer_question,
    cited_passages,
    open_index,
)
from fastapi_doctutor.retrieval import ANSWER_TOP_K, Retrieval

DATA_DIR = Path(os.getenv("DOCTUTOR_DATA_DIR") or Path(__file__).resolve().parent / "data")
TOPIC_LABELS = {
    "all": "Tất cả",
    "path-params": "Tham số đường dẫn",
    "query-params": "Tham số truy vấn",
    "body": "Dữ liệu yêu cầu",
    "response-model": "Mô hình phản hồi",
    "dependencies": "Dependency",
    "handling-errors": "Xử lý lỗi",
}
EXAMPLES = (
    (
        "handling-errors",
        "Lỗi HTTP 404",
        "Không tìm thấy item theo ID thì dùng HTTPException thế nào để trả lỗi 404?",
    ),
    (
        "query-params",
        "Tham số tùy chọn",
        "Tôi muốn tham số tìm kiếm q có thể bỏ trống và mặc định là None. Viết kiểu dữ liệu thế nào?",
    ),
    ("body", "Request body", "Khai báo một Pydantic model làm request body cho route POST thế nào?"),
)


@dataclass(frozen=True)
class Reply:
    text: str
    sources: list[tuple[int, Document]] = field(default_factory=list)
    error: bool = False


def get_reply(question: str, base_url: str, topic: str | None = None) -> Reply:
    try:
        store = open_index(DATA_DIR, base_url)
        sections = Retrieval(store, topic=topic).search(question, k=ANSWER_TOP_K)
        answer = answer_question(question, sections, base_url)
        return Reply(answer, cited_passages(answer, sections))
    except (ConnectionError, httpx.NetworkError, httpx.TimeoutException):
        return Reply(
            f"Không kết nối được với Ollama tại {base_url}. "
            "Hãy mở Ollama hoặc chạy `ollama serve`, rồi gửi lại câu hỏi.",
            error=True,
        )
    except ValueError as exc:
        return Reply(str(exc), error=True)
    except (ChromaError, KeyError, OSError):
        return Reply("Không đọc được chỉ mục Chroma. Hãy chạy lại lệnh `index`.", error=True)
    except ResponseError as exc:
        return Reply(f"Ollama báo lỗi khi xử lý yêu cầu. {exc}", error=True)


def render_reply(reply: Reply) -> None:
    if reply.error:
        st.error(reply.text)
        return
    if example := PYTHON_EXAMPLE.search(reply.text):
        st.markdown(reply.text[:example.start()].rstrip())
        st.code(example["code"].rstrip("\n"), language="python")
    else:
        st.markdown(reply.text)
    for number, section in reply.sources:
        title = section.metadata["title"]
        url = section.metadata["source_url"]
        st.markdown(f"**[{number}]** [{title}]({url})")
        with st.expander(f"Đọc đoạn nguồn [{number}]"):
            st.markdown(section.page_content)


def main() -> None:
    st.set_page_config(page_title="FastAPI DocTutor", layout="centered")
    st.title("FastAPI DocTutor")
    st.caption(f"Tài liệu FastAPI {FASTAPI_VERSION} · {len(TOPICS)} chủ đề")
    selected_topic = st.selectbox("Chủ đề", ("all", *TOPICS), format_func=TOPIC_LABELS.__getitem__)
    topic = None if selected_topic == "all" else selected_topic
    history: list[tuple[str, Reply]] = st.session_state.setdefault("history", [])
    example = None
    examples = [(label, question) for key, label, question in EXAMPLES if topic in (None, key)]
    if examples:
        with st.expander("Câu hỏi mẫu", expanded=not history):
            for column, (label, question) in zip(st.columns(len(examples)), examples):
                if column.button(label, width="stretch", help=question):
                    example = question

    for question, reply in history:
        with st.chat_message("user"):
            st.text(question)
        with st.chat_message("assistant"):
            render_reply(reply)

    question = (st.chat_input("Đặt câu hỏi về FastAPI") or example or "").strip()
    if question:
        with st.chat_message("user"):
            st.text(question)
        with st.chat_message("assistant"):
            with st.spinner("Đang tìm tài liệu và chuẩn bị câu trả lời…"):
                reply = get_reply(question, os.getenv("OLLAMA_HOST") or DEFAULT_OLLAMA_URL, topic)
            render_reply(reply)
        history.append((question, reply))


if __name__ == "__main__":
    main()
