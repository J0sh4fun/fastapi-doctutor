"""Rank the same indexed FastAPI passages with vector, BM25, and hybrid search."""

import re
from collections import defaultdict
from collections.abc import Collection
from functools import cached_property

from langchain_chroma import Chroma
from langchain_core.documents import Document
from rank_bm25 import BM25Okapi

from .portable import PortableStore
from .question import (
    asks_for_code,
    requested_alias,
    requested_query_default,
    requested_response_options,
    requested_upload_field,
    retrieval_query,
)
from .rag import PYTHON_EXAMPLE

STRATEGIES = ("auto", "vector", "bm25", "hybrid")
DEFAULT_STRATEGY = "auto"
ANSWER_TOP_K = 4
FUSION_DEPTH = 10
RRF_CONSTANT = 60
WORD = re.compile(r"\w+")


def _tokens(text: str) -> list[str]:
    return WORD.findall(text.casefold())


def _fuse(*rankings: list[Document]) -> list[Document]:
    documents = {}
    scores: dict[str, float] = defaultdict(float)
    for ranking in rankings:
        for rank, document in enumerate(ranking, 1):
            key = document.metadata["section_id"]
            documents[key] = document
            scores[key] += 1 / (RRF_CONSTANT + rank)
    # Python's stable sort prefers the earlier vector rank when scores tie.
    return [documents[key] for key in sorted(scores, key=scores.__getitem__, reverse=True)]


def _code_ranking(
    question: str, vector: list[Document], lexical: list[Document], hybrid: list[Document],
) -> list[Document]:
    # A named decorator option has a stronger evidence signal than generic model prose.
    options = requested_response_options(question)
    matches = [doc for doc in lexical if options.keys() & set(_tokens(doc.metadata.get("title", "")))]
    if requested_upload_field(question) and not re.search(r"\b(?:nhiều|multiple)\b|\blist\s*\[", question, re.I):
        # A named single-file field needs a direct UploadFile example before list examples.
        matches.extend(
            doc for doc in lexical
            if doc.metadata.get("topic") == "request-files"
            and "uploadfile" in _tokens(doc.metadata.get("title", ""))
            and PYTHON_EXAMPLE.search(doc.page_content)
        )
    # For explicit query contracts, keep lexical examples together before semantic matches.
    terms_first = bool(requested_alias(question) or requested_query_default(question))
    first = (*lexical[:2], *vector[:2]) if terms_first else (*lexical[:1], *vector[:2], *lexical[1:2])
    return list({doc.metadata["section_id"]: doc for doc in (*matches, *first, *hybrid)}.values())


class Retrieval:
    def __init__(
        self, store: Chroma | PortableStore, *, topic: str | None = None,
        topics: Collection[str] | None = None,
        metadata_filter: dict | None = None,
    ):
        self.store = store
        self.metadata_filter = {"topic": topic} if topic else metadata_filter
        if topics is not None and topic is None:
            self.metadata_filter = {"topic": {"$in": sorted(topics)}}

    @cached_property
    def _passages(self) -> list[Document]:
        index = self.store.get(where=self.metadata_filter, include=["documents", "metadatas"])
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

    @cached_property
    def _lexical_uploads(self) -> BM25Okapi | None:
        tokens = [
            _tokens(f"{doc.metadata.get('name', '')} {doc.metadata.get('location', '')}\n{doc.page_content}")
            for doc in self._passages
        ]
        return BM25Okapi(tokens) if any(tokens) else None

    def _bm25(self, query: str, depth: int, *, code: bool) -> list[Document]:
        index = self._lexical_with_code if code else self._lexical_prose
        return self._lexical_results(index, query, depth)

    def _lexical_results(self, index: BM25Okapi | None, query: str, depth: int) -> list[Document]:
        if index is None:
            return []
        terms = _tokens(query)
        scores = index.get_scores(terms)
        # Small topic filters can give a real match zero or negative IDF.
        matches = [i for i, counts in enumerate(index.doc_freqs) if any(term in counts for term in terms)]
        ranked = sorted(matches, key=scores.__getitem__, reverse=True)
        return [self._passages[position] for position in ranked[:depth]]

    def _vector(self, query: str, depth: int) -> list[Document]:
        filters = {"filter": self.metadata_filter} if self.metadata_filter else {}
        return self.store.similarity_search(query, k=depth, **filters)

    def compare(self, question: str, k: int) -> dict[str, list[Document]]:
        code = asks_for_code(question)
        query = retrieval_query(question)
        depth = max(k, FUSION_DEPTH)
        vector = self._vector(query, depth)
        lexical = self._bm25(query, depth, code=code)
        hybrid = _fuse(vector, lexical)
        automatic = _code_ranking(question, vector, lexical, hybrid) if code else vector
        return {
            "auto": automatic[:k],
            "vector": vector[:k],
            "bm25": lexical[:k],
            "hybrid": hybrid[:k],
        }

    def search_text(self, query: str, *, k: int, english_query: str = "") -> list[Document]:
        """Combine rankings without applying FastAPI-specific query rules."""
        depth = max(k, FUSION_DEPTH)
        vector = self._vector(query, depth)
        if not english_query or english_query.casefold() == query.casefold():
            return _fuse(vector, self._lexical_results(self._lexical_uploads, query, depth))[:k]
        bilingual_terms = " ".join(dict.fromkeys(_tokens(f"{query} {english_query}")))
        return _fuse(vector, self._vector(english_query, depth),
                     self._lexical_results(self._lexical_uploads, bilingual_terms, depth))[:k]

    def search(self, question: str, *, strategy: str = DEFAULT_STRATEGY, k: int) -> list[Document]:
        code = asks_for_code(question)
        query = retrieval_query(question)
        if strategy == "vector" or (strategy == "auto" and not code):
            return self._vector(query, max(k, FUSION_DEPTH))[:k]
        if strategy == "bm25":
            return self._bm25(query, k, code=code)
        if strategy in ("auto", "hybrid"):
            return self.compare(question, k)[strategy]
        raise ValueError(f"Phương pháp truy xuất không hợp lệ: {strategy}")
