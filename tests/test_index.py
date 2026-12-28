import json

import pytest
from langchain_core.documents import Document
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_ollama import OllamaEmbeddings

from fastapi_doctutor.rag import EMBEDDING_MODEL, FastAPIEmbeddings, _build_store, _chroma, open_index


def test_persistent_index_can_be_reopened_and_rebuilt_without_duplicates(tmp_path):
    embeddings = DeterministicFakeEmbedding(size=8)
    sections = [
        Document(page_content="About query params", metadata={"section_id": "query#intro", "topic": "query"}),
        Document(page_content="About dependencies", metadata={"section_id": "deps#intro", "topic": "deps"}),
    ]

    first = _build_store(tmp_path, sections, embeddings, "digest")
    reopened = _chroma(tmp_path, first["collection"], embeddings, create=False)
    matches = reopened.similarity_search("About dependencies", k=1)
    second = _build_store(tmp_path, sections, embeddings, "digest")

    assert matches[0].metadata["section_id"] == "deps#intro"
    assert first["section_count"] == first["added_count"] == 2
    assert first["topics"] == ["deps", "query"]
    assert second["collection"] == first["collection"]
    assert second["added_count"] == 0
    assert len(reopened.get(include=[])["ids"]) == 2


def test_document_embeddings_skip_repeated_code_and_queries_keep_the_instruction(monkeypatch):
    embedded = []

    def record_documents(self, texts):
        embedded.extend(texts)
        return [[1.0] for _ in texts]

    monkeypatch.setattr(OllamaEmbeddings, "embed_documents", record_documents)
    embeddings = FastAPIEmbeddings(model=EMBEDDING_MODEL)
    embeddings.embed_documents(["Share dependencies\n\n~~~python\nimport FastAPI\n~~~\n"])
    embeddings.embed_query("Làm sao dùng Depends?")

    assert embedded[0].strip() == "Share dependencies"
    assert embedded[1].startswith("Instruct: ")
    assert embedded[1].endswith("\nQuery: Làm sao dùng Depends?")


def test_legacy_index_requires_reindexing(tmp_path):
    (tmp_path / "index.json").write_text(json.dumps({"section_count": 33}), encoding="utf-8")
    with pytest.raises(ValueError, match="chưa có đủ chủ đề"):
        open_index(tmp_path, "http://localhost")
