import json

import numpy as np
import pytest
from langchain_core.documents import Document

from fastapi_doctutor.corpus import FASTAPI_VERSION
from fastapi_doctutor.portable import CORPUS_FILE, VECTORS_FILE, PortableStore, _manifest, read_corpus, read_vectors
from fastapi_doctutor.retrieval import Retrieval


def test_portable_lookup_without_encoder_keeps_sources_and_topic_filter():
    sections = [
        Document(page_content="UploadFile reads multipart file contents.", metadata={"topic": "request-files", "section_id": "files"}),
        Document(page_content="TestClient can send a multipart upload in a test.", metadata={"topic": "testing", "section_id": "test"}),
    ]
    store = PortableStore(sections)
    assert Retrieval(store, topic="request-files").search("UploadFile", strategy="bm25", k=5) == sections[:1]
    assert Retrieval(store, topic="cors").search("UploadFile", strategy="bm25", k=5) == []
    with pytest.raises(ValueError, match="chỉ mục vector"):
        Retrieval(store).search("UploadFile", strategy="vector", k=1)


def test_portable_index_matches_exact_corpus_and_honors_topic_profiles(tmp_path):
    sections = [
        Document(page_content="Default parameter.", metadata={"topic": "query-params", "section_id": "query"}),
        Document(page_content="TestClient.", metadata={"topic": "testing", "section_id": "test"}),
    ]
    corpus = tmp_path / CORPUS_FILE
    corpus.write_text(json.dumps({
        "fastapi_version": FASTAPI_VERSION, "passages": [item.model_dump() for item in sections],
    }), encoding="utf-8")
    documents, digest = read_corpus(tmp_path)
    manifest = _manifest(digest, documents)
    np.savez_compressed(tmp_path / VECTORS_FILE, vectors=np.eye(2), manifest=json.dumps(manifest))
    matrix, observed = read_vectors(tmp_path, documents, digest)
    assert observed == manifest
    store = PortableStore(documents, vectors=matrix, embed_query=lambda _: np.asarray([0, 1]))
    assert Retrieval(store).search("TestClient", strategy="vector", k=1) == sections[1:]
    assert Retrieval(store, topic="query-params").search("TestClient", strategy="vector", k=1) == sections[:1]
    with pytest.raises(ValueError, match="không khớp"):
        read_vectors(tmp_path, documents, "different corpus")
