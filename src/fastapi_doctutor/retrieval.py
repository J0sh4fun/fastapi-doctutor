"""Rank the same indexed FastAPI passages with vector, BM25, and hybrid search."""

import re
from collections import defaultdict
from functools import cached_property

from langchain_chroma import Chroma
from langchain_core.documents import Document
from rank_bm25 import BM25Okapi

from .question import asks_for_code, retrieval_query
from .rag import PYTHON_EXAMPLE

STRATEGIES = ("auto", "vector", "bm25", "hybrid")
DEFAULT_STRATEGY = "auto"
ANSWER_TOP_K = 4
FUSION_DEPTH = 10
LEXICAL_CODE_SLOTS = 3
RRF_CONSTANT = 60
WORD = re.compile(r"\w+")


def _tokens(text: str) -> list[str]:
    return WORD.findall(text.casefold())


def _fuse(vector: list[Document], lexical: list[Document]) -> list[Document]:
    documents = {}
    scores: dict[str, float] = defaultdict(float)
    for ranking in (vector, lexical):
        for rank, document in enumerate(ranking, 1):
            key = document.metadata["section_id"]
            documents[key] = document
            scores[key] += 1 / (RRF_CONSTANT + rank)
    # Python's stable sort prefers the earlier vector rank when scores tie.
    return [documents[key] for key in sorted(scores, key=scores.__getitem__, reverse=True)]


class Retrieval:
    def __init__(self, store: Chroma):
        self.store = store

    @cached_property
    def _passages(self) -> list[Document]:
        index = self.store.get(include=["documents", "metadatas"])
        passages = [
            Document(page_content=text, metadata=metadata)
            for text, metadata in zip(index["documents"], index["metadatas"], strict=True)
        ]
        return sorted(passages, key=lambda doc: doc.metadata["section_id"])

    @cached_property
    def _lexical_prose(self) -> BM25Okapi | None:
        tokens = [_tokens(PYTHON_EXAMPLE.sub("", doc.page_content)) for doc in self._passages]
        return BM25Okapi(tokens) if any(tokens) else None

    @cached_property
    def _lexical_with_code(self) -> BM25Okapi | None:
        tokens = [_tokens(doc.page_content) for doc in self._passages]
        return BM25Okapi(tokens) if any(tokens) else None

    def _bm25(self, query: str, depth: int, *, code: bool) -> list[Document]:
        index = self._lexical_with_code if code else self._lexical_prose
        if index is None:
            return []
        scores = index.get_scores(_tokens(query))
        ranked = sorted(range(len(self._passages)), key=scores.__getitem__, reverse=True)
        return [self._passages[position] for position in ranked[:depth] if scores[position] > 0]

    def compare(self, question: str, k: int) -> dict[str, list[Document]]:
        code = asks_for_code(question)
        query = retrieval_query(question)
        depth = max(k, FUSION_DEPTH)
        vector = self.store.similarity_search(query, k=depth)
        lexical = self._bm25(query, depth, code=code)
        hybrid = _fuse(vector, lexical)
        # Preserve exact API matches even when several broad passages rank in both lists.
        automatic = (
            list({
                item.metadata["section_id"]: item
                for item in (*lexical[:LEXICAL_CODE_SLOTS], *hybrid)
            }.values())
            if code else vector
        )
        return {
            "auto": automatic[:k],
            "vector": vector[:k],
            "bm25": lexical[:k],
            "hybrid": hybrid[:k],
        }

    def search(self, question: str, *, strategy: str = DEFAULT_STRATEGY, k: int) -> list[Document]:
        code = asks_for_code(question)
        query = retrieval_query(question)
        if strategy == "vector" or (strategy == "auto" and not code):
            return self.store.similarity_search(query, k=max(k, FUSION_DEPTH))[:k]
        if strategy == "bm25":
            return self._bm25(query, k, code=code)
        if strategy in ("auto", "hybrid"):
            return self.compare(question, k)[strategy]
        raise ValueError(f"Phương pháp truy xuất không hợp lệ: {strategy}")
