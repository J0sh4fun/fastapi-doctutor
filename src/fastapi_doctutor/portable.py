"""Build and open a read-only corpus and a portable cosine index for Spaces."""

import argparse
import json
from collections.abc import Callable, Collection
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
from langchain_core.documents import Document

from .corpus import FASTAPI_VERSION, TOPICS, get_archive, load_sections
from .rag import INDEX_FORMAT, QUERY_INSTRUCTION
from .transformers_backend import EMBEDDING_DTYPE, EMBEDDING_REPO, EMBEDDING_REVISION, EMBEDDING_TOKENS

CORPUS_FILE = "corpus.json"
VECTORS_FILE = "vectors.npz"
VECTOR_FORMAT = "cosine-npz-v1"


def read_corpus(directory: Path) -> tuple[list[Document], str]:
    raw = (directory / CORPUS_FILE).read_bytes()
    payload = json.loads(raw)
    if payload["fastapi_version"] != FASTAPI_VERSION:
        raise ValueError("Corpus không khớp phiên bản FastAPI.")
    documents = [Document(**item) for item in payload["passages"]]
    ids = [doc.metadata["section_id"] for doc in documents]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("Corpus rỗng hoặc trùng mã mục nguồn.")
    return documents, sha256(raw).hexdigest()


def _manifest(corpus_sha: str, documents: list[Document]) -> dict:
    return {
        "fastapi_version": FASTAPI_VERSION,
        "corpus_sha256": corpus_sha,
        "section_count": len(documents),
        "topics": sorted({doc.metadata["topic"] for doc in documents}),
        "vector_format": VECTOR_FORMAT,
        "document_format": INDEX_FORMAT,
        "embedding_model": EMBEDDING_REPO,
        "embedding_revision": EMBEDDING_REVISION,
        "embedding_dtype": EMBEDDING_DTYPE,
        "embedding_max_tokens": EMBEDDING_TOKENS,
        "query_instruction": QUERY_INSTRUCTION,
    }


def read_vectors(directory: Path, documents: list[Document], corpus_sha: str) -> tuple[np.ndarray, dict]:
    with np.load(directory / VECTORS_FILE, allow_pickle=False) as archive:
        manifest = json.loads(archive["manifest"].item())
        vectors = archive["vectors"]
    if manifest != _manifest(corpus_sha, documents):
        raise ValueError("Chỉ mục vector không khớp corpus hoặc encoder.")
    if vectors.ndim != 2 or vectors.shape[0] != len(documents) or not np.isfinite(vectors).all():
        raise ValueError("Ma trận vector không hợp lệ.")
    return vectors, manifest


class PortableStore:
    """Use the same retrieval strategies for CPU lookup and the ZeroGPU vector index."""

    def __init__(
        self, documents: list[Document], *, vectors: np.ndarray | None = None,
        embed_query: Callable[[str], np.ndarray] | None = None, topics: Collection[str] | None = None,
    ):
        self.documents = documents
        self.vectors = vectors
        self.embed_query = embed_query
        self.topics = topics

    def _positions(self, topic: dict | None) -> list[int]:
        selected = topic.get("topic") if topic else None
        allowed = set(selected["$in"]) if isinstance(selected, dict) else {selected} if selected else None
        return [
            index for index, doc in enumerate(self.documents)
            if (self.topics is None or doc.metadata["topic"] in self.topics)
            and (allowed is None or doc.metadata["topic"] in allowed)
        ]

    def get(self, *, where: dict | None, include: list[str]) -> dict:
        selected = [self.documents[index] for index in self._positions(where)]
        return {
            "documents": [doc.page_content for doc in selected],
            "metadatas": [doc.metadata for doc in selected],
        }

    def similarity_search(self, query: str, *, k: int, filter: dict | None = None) -> list[Document]:
        if self.vectors is None or self.embed_query is None:
            raise ValueError("Chưa có chỉ mục vector cho cấu hình này.")
        positions = self._positions(filter)
        if not positions:
            return []
        scores = self.vectors[positions] @ self.embed_query(query)
        ranked = np.argsort(-scores, kind="stable")[:k]
        return [self.documents[positions[index]] for index in ranked]


def prepare_corpus(directory: Path, data_dir: Path) -> tuple[list[Document], str]:
    sections = sorted(load_sections(get_archive(data_dir)), key=lambda doc: doc.metadata["section_id"])
    corpus = json.dumps({
        "fastapi_version": FASTAPI_VERSION,
        "passages": [{"page_content": doc.page_content, "metadata": doc.metadata} for doc in sections],
    }, ensure_ascii=False).encode("utf-8")
    manifest = _manifest(sha256(corpus).hexdigest(), sections)
    if set(manifest["topics"]) != set(TOPICS):
        raise ValueError("Kho đóng gói phải có đủ các chủ đề beta.")
    directory.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=directory, delete=False) as pending:
        temp = Path(pending.name)
        try:
            pending.write(corpus)
            pending.close()
            temp.replace(directory / CORPUS_FILE)
        finally:
            pending.close()
            temp.unlink(missing_ok=True)
    return sections, manifest["corpus_sha256"]


def write_vectors(
    directory: Path, sections: list[Document], corpus_sha: str, embed_documents: Callable[[list[str]], np.ndarray],
) -> dict:
    manifest = _manifest(corpus_sha, sections)
    chunks = []
    for start in range(0, len(sections), 8):
        chunks.append(embed_documents([doc.page_content for doc in sections[start:start + 8]]))
        print(f"Đã tạo vector cho {min(start + 8, len(sections))}/{len(sections)} mục", flush=True)
    directory.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=directory, delete=False) as pending:
        temp = Path(pending.name)
        try:
            np.savez_compressed(pending, vectors=np.concatenate(chunks), manifest=json.dumps(manifest))
            pending.close()
            temp.replace(directory / VECTORS_FILE)
        finally:
            pending.close()
            temp.unlink(missing_ok=True)
    return manifest


def build(directory: Path, data_dir: Path, *, cache_dir: Path | None, offline: bool) -> dict:
    from .transformers_backend import QwenEncoder

    sections, digest = prepare_corpus(directory, data_dir)
    encoder = QwenEncoder("cpu", cache_dir=cache_dir, offline=offline)
    return write_vectors(directory, sections, digest, encoder.documents)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--output", type=Path, default=Path("data/portable"))
    parser.add_argument("--cache-dir", type=Path)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    print(json.dumps(build(args.output, args.data_dir, cache_dir=args.cache_dir, offline=args.offline), indent=2))


if __name__ == "__main__":
    main()
