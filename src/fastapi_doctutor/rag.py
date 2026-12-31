"""Persist and query a local vector index of the pinned tutorial."""

import json
import re
from collections.abc import Callable
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter

from chromadb.config import Settings
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama, OllamaEmbeddings
from markdown_it import MarkdownIt
from ollama import Client, ResponseError
from pydantic import BaseModel, StrictInt, TypeAdapter, ValidationError

from .code_validation import example_problem, repair_route_decorators, restore_encoded_newlines
from .corpus import FASTAPI_VERSION, TOPICS, get_archive, load_sections
from .question import asks_for_code, example_requirements, requested_alias

EMBEDDING_MODEL = "qwen3-embedding:0.6b"
CHAT_MODEL = "qwen3:4b-instruct-2507-q4_K_M"
DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"
INSUFFICIENT_EVIDENCE = "Tài liệu hiện có chưa đủ để trả lời câu hỏi này."
UNVERIFIED_EXAMPLE = "Chưa xác minh được ví dụ Python cho yêu cầu này."
INDEX_FORMAT = "section-prose-v1"
PYTHON_EXAMPLE = re.compile(
    r"(?ms)^[ \t]*(?P<fence>~{3,})python[ \t]*\n(?P<code>.*?)^[ \t]*(?P=fence)[ \t]*(?:\n|$)"
)
QUERY_INSTRUCTION = (
    "Given a Vietnamese FastAPI question, retrieve English documentation "
    "passages that answer it."
)
CITATION = re.compile(r"\[([0-9]+)\]")
NAMED_API = re.compile(
    r"\b(?:dùng|sử dụng|khai báo|cấu hình|import|use|bằng)\s+"
    r"(?:(?:một|API|lớp|hàm|middleware|endpoint)\s+)*[\x60]?([A-Za-z][A-Za-z0-9_]*)",
    re.IGNORECASE,
)
LOCAL_TYPE = re.compile(
    r"\b(?:viết|tạo|đặt tên|khai báo|định nghĩa)\s+(?:một\s+)?"
    r"(?:(?:hai\s+)?(?:model|lớp|class|alias)(?:\s+tên)?\s+)[\x60]?([A-Za-z][A-Za-z0-9_]*)",
    re.IGNORECASE,
)
PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Bạn là trợ lý học FastAPI. Chỉ dùng các tài liệu đã cho để giải thích "
            "cách dùng API. Nguồn phải mô tả trực tiếp API hoặc hành vi chính được hỏi. "
            "Chỉ trả về một đối tượng JSON có đúng ba trường answer, code và citations. "
            "Nếu chỉ có ví dụ FastAPI chung hoặc thiếu căn cứ, trả answer=null, code=null, "
            "citations=[]. Khi đủ căn cứ, answer là lời giải bằng tiếng Việt trong "
            "một hoặc hai câu, "
            "citations là danh sách số của những đoạn thực sự hỗ trợ lời giải. "
            "Mỗi nhận định phải có nguồn hỗ trợ trực tiếp. Bỏ các tùy chọn FastAPI ngoài yêu cầu. "
            "Đặt mã Python trong trường code, không dùng khung Markdown trong trường này. "
            "Giữ nguyên method, đường dẫn, tên và kiểu tham số, giá trị mặc định, ID "
            "cụ thể, status, JSON và header mà người hỏi nêu. Áp dụng mẫu trong tài liệu "
            "với dữ liệu của đề bài, không lấy đường dẫn hoặc giá trị mẫu thay thế. "
            "Nếu được yêu cầu file chạy độc lập, viết đủ import, app và route. "
            "Dùng cú pháp decorator Python như @app.get(\"/path\"). "
            "Không lặp mã hoặc số trích dẫn trong lời giải.",
        ),
        ("human", "Câu hỏi: {question}\n\nTài liệu:\n{context}\n\n{example_requirement}"),
    ]
)


class ModelAnswer(BaseModel):
    answer: str | None
    code: str | None
    citations: list[StrictInt]


class CodeAnswer(ModelAnswer):
    answer: str
    code: str


class MissingEvidence(ModelAnswer):
    answer: None
    code: None


CODE_ANSWER_SCHEMA = TypeAdapter(CodeAnswer | MissingEvidence).json_schema()


class FastAPIEmbeddings(OllamaEmbeddings):
    """Apply the Qwen retrieval instruction on the query side only."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        # The same Python example can appear under several headings. Rank the
        # explanations and keep the complete examples in the retrieved passages.
        return super().embed_documents([PYTHON_EXAMPLE.sub("", text) for text in texts])

    def embed_query(self, text: str) -> list[float]:
        query = f"Instruct: {QUERY_INSTRUCTION}\nQuery: {text}"
        return super().embed_documents([query])[0]


def embedding_digest(base_url: str) -> str:
    for model in Client(host=base_url, timeout=15).list().models:
        if model.model == EMBEDDING_MODEL and model.digest:
            return model.digest
    raise ValueError(f"Thiếu mô hình {EMBEDDING_MODEL}. Chạy ollama pull {EMBEDDING_MODEL}.")


def _chroma(
    data_dir: Path, collection: str, embeddings: Embeddings, *, create: bool
) -> Chroma:
    return Chroma(
        collection_name=collection,
        persist_directory=str(data_dir / "chroma"),
        embedding_function=embeddings,
        client_settings=Settings(anonymized_telemetry=False),
        collection_configuration={"hnsw": {"space": "cosine"}} if create else None,
        create_collection_if_not_exists=create,
    )


def _build_store(
    data_dir: Path, sections: list[Document], embeddings: Embeddings, digest: str
) -> dict:
    if not sections:
        raise ValueError("Không có đoạn tài liệu để lập chỉ mục.")

    documents = {}
    for section in sections:
        payload = json.dumps(
            [section.page_content, section.metadata], ensure_ascii=False, sort_keys=True
        )
        documents[sha256(payload.encode("utf-8")).hexdigest()] = section

    fingerprint = sha256(
        "\n".join([INDEX_FORMAT, EMBEDDING_MODEL, digest, *sorted(documents)]).encode()
    ).hexdigest()
    collection = f"fastapi-{fingerprint}"
    store = _chroma(data_dir, collection, embeddings, create=True)
    indexed = set(store.get(include=[])["ids"])
    pending = [key for key in documents if key not in indexed]
    for offset in range(0, len(pending), 8):
        batch = pending[offset : offset + 8]
        store.add_documents([documents[key] for key in batch], ids=batch)

    manifest = {
        "fastapi_version": FASTAPI_VERSION,
        "collection": collection,
        "embedding_model": EMBEDDING_MODEL,
        "embedding_digest": digest,
        "index_format": INDEX_FORMAT,
        "topics": sorted({section.metadata["topic"] for section in documents.values()}),
        "section_count": len(documents),
    }
    with NamedTemporaryFile(
        dir=data_dir, mode="w", encoding="utf-8", delete=False
    ) as temp:
        path = Path(temp.name)
        try:
            json.dump(manifest, temp, indent=2)
            temp.write("\n")
            temp.close()
            path.replace(data_dir / "index.json")
        finally:
            temp.close()
            path.unlink(missing_ok=True)
    return manifest | {"added_count": len(pending)}


def build_index(data_dir: Path, base_url: str) -> dict:
    digest = embedding_digest(base_url)
    sections = load_sections(get_archive(data_dir))
    embeddings = FastAPIEmbeddings(
        model=EMBEDDING_MODEL, base_url=base_url, client_kwargs={"timeout": 120}
    )
    return _build_store(data_dir, sections, embeddings, digest)


def open_index(data_dir: Path, base_url: str, *, timeout: float = 120) -> Chroma:
    manifest_path = data_dir / "index.json"
    if not manifest_path.is_file():
        raise ValueError("Chưa có chỉ mục. Chạy lệnh index trước.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("topics") != sorted(TOPICS):
        raise ValueError("Chỉ mục chưa có đủ chủ đề của bản hiện tại. Chạy lại lệnh `index`.")
    if (
        manifest["fastapi_version"] != FASTAPI_VERSION
        or manifest["embedding_model"] != EMBEDDING_MODEL
        or manifest["embedding_digest"] != embedding_digest(base_url)
        or manifest.get("index_format") != INDEX_FORMAT
    ):
        raise ValueError("Phiên bản tài liệu hoặc mô hình đã thay đổi. Chạy lại lệnh index.")
    embeddings = FastAPIEmbeddings(
        model=EMBEDDING_MODEL, base_url=base_url, client_kwargs={"timeout": timeout}
    )
    return _chroma(data_dir, manifest["collection"], embeddings, create=False)


def cited_passages(answer: str, sections: list[Document]) -> list[tuple[int, Document]]:
    """Resolve citation markers in prose to the original numbered passages."""
    numbers = dict.fromkeys(
        int(match)
        for token in MarkdownIt("commonmark").parse(answer)
        for child in (token.children or [])
        if child.type == "text"
        for match in CITATION.findall(child.content)
    )
    if any(number < 1 or number > len(sections) for number in numbers):
        return []
    return [(number, sections[number - 1]) for number in numbers]


def _grounded_text(result: ModelAnswer, section_count: int) -> str | None:
    text = (result.answer or "").strip()
    numbers = list(dict.fromkeys(result.citations))
    if not text or not numbers or any(not 1 <= number <= section_count for number in numbers):
        return None
    # Only render code from the separately validated field.
    if any(token.type in ("fence", "code_block") for token in MarkdownIt().parse(text)):
        return None
    return f"{text}\n\nNguồn {' '.join(f'[{number}]' for number in numbers)}."


def _render_code(text: str, code: str) -> str:
    fence = "~" * max(3, 1 + max(map(len, re.findall(r"~+", code)), default=0))
    return f"{text}\n\n{fence}python\n{code}\n{fence}"


def _python_text(value: str | None) -> str:
    code = (value or "").strip()
    tokens = MarkdownIt().parse(code)
    if len(tokens) == 1 and tokens[0].type == "fence" and tokens[0].info.strip() in ("", "python", "py"):
        return tokens[0].content.strip()
    return code


def _reference_context(sections: list[Document], wants_code: bool) -> str:
    seen_examples: set[str] = set()

    def keep_first(match: re.Match[str]) -> str:
        block = match[0].strip()
        if block in seen_examples:
            return ""
        seen_examples.add(block)
        return match[0]

    return "\n\n".join(
        f"[{number}] "
        + (PYTHON_EXAMPLE.sub(keep_first, section.page_content) if wants_code else section.page_content)
        for number, section in enumerate(sections, 1)
    )


def _missing_named_api(question: str, sections: list[Document]) -> bool:
    # Compound Python class names are stronger signals of a specific API than
    # generic terms like HTTP or Python. Match whole identifiers in the evidence.
    evidence_tokens = set(
        re.findall(r"[A-Za-z][A-Za-z0-9_]*", "\n".join(section.page_content for section in sections))
    )
    local_names = {*LOCAL_TYPE.findall(question), "FastAPI", "Pydantic", requested_alias(question)}
    return any(
        name[0].isupper()
        and any(char.isupper() for char in name[1:])
        and any(char.islower() for char in name)
        and name not in local_names
        and name not in evidence_tokens
        for name in NAMED_API.findall(question)
    )


def answer_question(
    question: str, sections: list[Document], base_url: str, *, deadline: float | None = None,
) -> str:
    if not sections or _missing_named_api(question, sections):
        return INSUFFICIENT_EVIDENCE
    response_format = CODE_ANSWER_SCHEMA if asks_for_code(question) else ModelAnswer.model_json_schema()

    def invoke(messages: list[BaseMessage]) -> AIMessage:
        timeout = 120 if deadline is None else deadline - perf_counter()
        if timeout <= 0:
            raise TimeoutError("Ollama response deadline exceeded.")
        model = ChatOllama(
            model=CHAT_MODEL,
            base_url=base_url,
            temperature=0,
            num_ctx=6144,
            num_predict=550,
            format=response_format,
            client_kwargs={"timeout": timeout},
        )
        if deadline is None:
            return model.invoke(messages)
        response = None
        with closing(model.stream(messages)) as chunks:
            for chunk in chunks:
                if perf_counter() >= deadline:
                    raise TimeoutError("Ollama response deadline exceeded.")
                response = chunk if response is None else response + chunk
        if response is None:
            raise ValueError("Ollama không trả dữ liệu.")
        return response

    try:
        return generate_answer(question, sections, invoke)
    except ResponseError as exc:
        if exc.status_code == 404:
            raise ValueError(f"Thiếu mô hình {CHAT_MODEL}. Chạy ollama pull {CHAT_MODEL}.") from exc
        raise


def generate_answer(
    question: str, sections: list[Document], invoke: Callable[[list[BaseMessage]], AIMessage],
) -> str:
    """Share response validation and the single repair between model runtimes."""
    if not sections or _missing_named_api(question, sections):
        return INSUFFICIENT_EVIDENCE
    wants_code = asks_for_code(question)
    messages = PROMPT.format_messages(
        question=question,
        context=_reference_context(sections, wants_code),
        example_requirement=example_requirements(question) if wants_code else "",
    )
    grounded = None
    for attempt in range(2):
        response = invoke(messages)
        if response.response_metadata.get("done_reason") == "length":
            problem = "Câu trả lời bị cắt. Hãy viết ngắn gọn và trả về JSON hoàn chỉnh."
        else:
            try:
                raw = response.text.strip()
                if match := re.fullmatch(r"```(?:json)?\s*\n(.*?)\n\s*```", raw, re.I | re.S):
                    raw = match[1]
                result = ModelAnswer.model_validate_json(raw)
            except ValidationError:
                problem = "Kết quả phải là JSON đúng định dạng answer, code và citations."
            else:
                text = _grounded_text(result, len(sections))
                if text is None:
                    return (
                        f"{grounded}\n\n{UNVERIFIED_EXAMPLE}"
                        if grounded else INSUFFICIENT_EVIDENCE
                    )
                grounded = text
                code = repair_route_decorators(restore_encoded_newlines(_python_text(result.code)))
                if not code and not wants_code:
                    return text
                problem = example_problem(code, question) if code else "Cần bổ sung mã Python."
                if problem is None:
                    return _render_code(text, code)
                if not wants_code:
                    return text
        if attempt == 0:
            messages = [
                *messages, response,
                HumanMessage(
                    content=f"Sửa một lần. {problem} Viết lại mã đầy đủ và giữ mọi route của đề bài.\n"
                    + (example_requirements(question) if wants_code else "")
                ),
            ]
    if grounded:
        return f"{grounded}\n\n{UNVERIFIED_EXAMPLE}"
    raise ValueError("Mô hình chưa trả về câu trả lời đúng định dạng. Hãy thử hỏi cụ thể hơn.")
