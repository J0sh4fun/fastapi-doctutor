"""Shared retrieval and response pipeline for Gradio and local acceptance runs."""

import logging
import os
import re
from pathlib import Path
from time import perf_counter
from urllib.parse import urljoin
from zipfile import BadZipFile

from langchain_core.documents import Document
from markdown_it import MarkdownIt

from .corpus import CORE_TOPICS
from .lessons import LESSONS
from .portable import VECTORS_FILE, PortableStore, read_corpus, read_vectors
from .rag import DEFAULT_OLLAMA_URL, INSUFFICIENT_EVIDENCE, answer_question, cited_passages, generate_answer, open_index
from .retrieval import ANSWER_TOP_K, Retrieval
from .transformers_backend import QwenChat, QwenEncoder

LOGGER = logging.getLogger(__name__)
QUESTION_LIMIT = 800
CONTEXT_CHAR_LIMIT = 12_000
LOOKUP_EMPTY = "Chưa tìm được mục tài liệu phù hợp với câu hỏi này."
AI_UNAVAILABLE = "AI đang không khả dụng. Bạn vẫn có thể đọc kết quả trong mục Tra cứu."
AI_TIMEOUT = "AI xử lý quá thời gian. Bạn vẫn có thể đọc kết quả trong mục Tra cứu."
CORPUS_UNAVAILABLE = "Kho tài liệu đang không khả dụng. Vui lòng thử lại sau."
OLLAMA_REQUEST_SECONDS = 90
ADMONITION = re.compile(r"/// (info|tip|note|check|warning|danger)(?: \| (.+))?")
INTERNAL_LINK = re.compile(r"\]\(([^\s()]+)\)\{\.internal-link target=_blank\}")


def lookup_markdown(doc: Document) -> str:
    """Render MkDocs extensions in the excerpt without editing the indexed passage."""
    source_url = doc.metadata["source_url"]
    lines = doc.page_content.splitlines()
    code_lines = {
        line for token in MarkdownIt("commonmark").parse(doc.page_content)
        if token.type in ("fence", "code_block") and token.map
        for line in range(*token.map)
    }
    output = [f"### [{doc.metadata['title']}]({source_url})", ""]
    admonition_open = False
    for index, line in enumerate(lines):
        if index not in code_lines:
            if match := ADMONITION.fullmatch(line):
                output.extend((f"**{match[2] or match[1].capitalize()}**", ""))
                admonition_open = True
                continue
            if line == "///" and admonition_open:
                admonition_open = False
                continue
            line = INTERNAL_LINK.sub(lambda match: f"]({urljoin(source_url, match[1])})", line)
        output.append(line)
    return "\n".join(output)


def ollama_urls(shared_url: str | None = None) -> tuple[str, str]:
    shared_url = shared_url or os.getenv("OLLAMA_HOST") or DEFAULT_OLLAMA_URL
    return (
        os.getenv("DOCTUTOR_OLLAMA_EMBED_URL") or shared_url,
        os.getenv("DOCTUTOR_OLLAMA_GENERATE_URL") or shared_url,
    )


def question_text(question: str) -> str:
    question = question.strip()
    if not question or len(question) > QUESTION_LIMIT:
        raise ValueError(f"Nhập câu hỏi từ 1 đến {QUESTION_LIMIT} ký tự.")
    return question


def source_list(sections: list[tuple[int, Document]]) -> list[dict]:
    return [
        {"number": number, "section_id": doc.metadata["section_id"], "url": doc.metadata["source_url"]}
        for number, doc in sections
    ]


def answer_context(ranking: list[Document]) -> list[Document]:
    context = []
    remaining = CONTEXT_CHAR_LIMIT
    for section in ranking[:ANSWER_TOP_K]:
        if len(section.page_content) > remaining:
            break
        context.append(section)
        remaining -= len(section.page_content)
    return context


class DocTutor:
    def __init__(self, directory: Path):
        self.documents = []
        self.encoder = self.chat = self.matrix = None
        self.manifest = None
        self.ollama_store = self.ollama_generation_url = None
        self.corpus_error = False
        try:
            documents, digest = read_corpus(directory)
            if any(not {"topic", "title", "source_url"} <= doc.metadata.keys() for doc in documents):
                raise ValueError("Thiếu metadata trong kho tài liệu.")
            self.documents = documents
        except (OSError, KeyError, TypeError, ValueError) as exc:
            self.corpus_error = True
            LOGGER.warning("Corpus unavailable: %s", type(exc).__name__)
        self.topics = sorted({doc.metadata["topic"] for doc in self.documents})
        corpus_store = PortableStore(self.documents)
        self.lookup_indexes = {
            key: Retrieval(corpus_store, topic=None if key == "all" else key)
            for key in ("all", *self.topics)
        }
        self.sections = {doc.metadata["section_id"]: doc for doc in self.documents}
        if not self.corpus_error and (directory / VECTORS_FILE).exists():
            try:
                self.matrix, self.manifest = read_vectors(directory, self.documents, digest)
            except (OSError, EOFError, BadZipFile, KeyError, ValueError) as exc:
                LOGGER.warning("Portable index unavailable: %s", type(exc).__name__)

    @property
    def ai_available(self) -> bool:
        return self.chat is not None or self.ollama_store is not None

    def load_models(self, device: str, *, cache_dir: Path | None = None, offline: bool = False) -> None:
        if self.matrix is None:
            raise RuntimeError("The portable index is unavailable.")
        encoder = QwenEncoder(device, cache_dir=cache_dir, offline=offline)
        chat = QwenChat(device, cache_dir=cache_dir, offline=offline)
        self.encoder, self.chat = encoder, chat

    def load_ollama(self, data_dir: Path, embedding_url: str, generation_url: str | None = None) -> None:
        if self.corpus_error:
            raise RuntimeError("The corpus is unavailable.")
        store = open_index(data_dir, embedding_url, timeout=15)
        indexed = store.get(include=["documents", "metadatas"])
        by_id = {
            meta["section_id"]: (meta, text)
            for meta, text in zip(indexed["metadatas"], indexed["documents"], strict=True)
        }
        if by_id != {key: (doc.metadata, doc.page_content) for key, doc in self.sections.items()}:
            raise ValueError("Chỉ mục Ollama không khớp kho tài liệu Gradio.")
        self.ollama_store = store
        self.ollama_generation_url = generation_url or embedding_url

    def lookup(self, question: str, topic: str) -> str:
        if self.corpus_error:
            return CORPUS_UNAVAILABLE
        try:
            question = question_text(question)
            retriever = self.lookup_indexes[topic]
        except (KeyError, ValueError):
            return f"Nhập câu hỏi từ 1 đến {QUESTION_LIMIT} ký tự và chọn một chủ đề hợp lệ."
        sections = retriever.search(question, strategy="bm25", k=5)
        return "\n\n".join(lookup_markdown(doc) for doc in sections) or LOOKUP_EMPTY

    def lesson(self, topic: str) -> tuple[str, str]:
        if self.corpus_error:
            return CORPUS_UNAVAILABLE, ""
        lesson = LESSONS.get(topic)
        if lesson is None or lesson.source not in self.sections:
            return "Chưa tìm được bài mẫu cho chủ đề này.", ""
        section = self.sections[lesson.source]
        return f"{lesson.exercise}\n\n[Đọc tài liệu FastAPI]({section.metadata['source_url']})", lesson.code

    def retrieve(self, question: str, topic: str, *, strategy: str = "auto", core: bool = False):
        store = self.ollama_store
        if store is None:
            if self.encoder is None:
                raise RuntimeError("The query encoder is unavailable.")
            store = PortableStore(self.documents, vectors=self.matrix, embed_query=self.encoder.query)
        retriever = Retrieval(store, topic=None if topic == "all" else topic, topics=CORE_TOPICS if core else None)
        if strategy == "compare":
            return retriever.compare(question, 5)
        return retriever.search(question, k=ANSWER_TOP_K, strategy=strategy)

    def generate(self, question: str, ranking: list[Document], *, deadline: float | None = None) -> dict:
        started = perf_counter()
        context = answer_context(ranking)
        if self.ollama_generation_url:
            answer = answer_question(
                question, context, self.ollama_generation_url,
                deadline=started + OLLAMA_REQUEST_SECONDS if deadline is None else deadline,
            )
        elif self.chat is not None:
            answer = generate_answer(question, context, self.chat.invoke)
        else:
            raise RuntimeError("The answer model is unavailable.")
        return {
            "answer": answer,
            "citations": source_list(cited_passages(answer, context)),
            "insufficient_evidence": answer == INSUFFICIENT_EVIDENCE,
            "context_section_ids": [doc.metadata["section_id"] for doc in context],
            "seconds": round(perf_counter() - started, 3),
        }

    def ask(self, question: str, topic: str) -> dict:
        started = perf_counter()
        ranking = self.retrieve(question, topic)
        retrieval_seconds = perf_counter() - started
        result = self.generate(question, ranking, deadline=started + OLLAMA_REQUEST_SECONDS)
        return result | {"retrieval_seconds": round(retrieval_seconds, 4)}
