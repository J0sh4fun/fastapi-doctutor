from unittest.mock import Mock

from langchain_core.documents import Document
from langchain_core.embeddings import DeterministicFakeEmbedding

from fastapi_doctutor.rag import _build_store, _chroma
from fastapi_doctutor.retrieval import FUSION_DEPTH, Retrieval
from fastapi_doctutor.question import asks_for_code


def test_compare_uses_the_same_passages_and_promotes_results_found_by_both_methods():
    vector = Document(page_content="About query params", metadata={"section_id": "vector"})
    shared = Document(page_content="About exceptional errors", metadata={"section_id": "shared"})
    other = Document(page_content="About dependencies", metadata={"section_id": "other"})
    store = Mock()
    store.similarity_search.return_value = [vector, shared, other]
    store.get.return_value = {
        "documents": [doc.page_content for doc in (vector, shared, other)],
        "metadatas": [doc.metadata for doc in (vector, shared, other)],
    }

    retrieval = Retrieval(store)
    assert retrieval.compare("exceptional", 2) == {
        "auto": [vector, shared],
        "vector": [vector, shared],
        "bm25": [shared],
        "hybrid": [shared, vector],
    }
    store.similarity_search.assert_called_once_with("exceptional", k=FUSION_DEPTH)
    assert retrieval.search("unmatched", strategy="hybrid", k=2) == [vector, shared]


def test_code_requests_retrieve_exact_terms_found_only_in_examples():
    header = Document(
        page_content='Add custom headers\n\n~~~python\nheaders={"X-Error": "blocked"}\n~~~',
        metadata={"section_id": "header"},
    )
    prose = [
        Document(page_content=text, metadata={"section_id": key})
        for key, text in (("defaults", "Query defaults"), ("dependency", "Create a dependency"))
    ]
    store = Mock()
    store.similarity_search.return_value = prose
    store.get.return_value = {
        "documents": [doc.page_content for doc in [header, *prose]],
        "metadatas": [doc.metadata for doc in [header, *prose]],
    }

    retrieval = Retrieval(store)
    assert retrieval.search("Viết file Python chạy độc lập có header X-Error", k=2)[0] == header
    query = store.similarity_search.call_args.args[0]
    assert "X-Error" in query
    assert "chạy độc lập" not in query


def test_mentions_of_a_fastapi_application_are_not_implementation_requests():
    assert not asks_for_code("Ứng dụng FastAPI trả status code nào khi thiếu tham số?")


def test_all_strategies_filter_before_ranking_chroma_passages(tmp_path):
    sections = [
        ("body", "identifiers", "inventory Pydantic input"),
        ("body", "decode", "decode JSON payload"),
        ("body", "optional", "optional string field"),
        ("query-params", "inventory", "inventory pagination"),
    ]
    documents = [
        Document(page_content=text, metadata={"section_id": f"{topic}#{key}", "topic": topic})
        for topic, key, text in sections
    ]
    embeddings = DeterministicFakeEmbedding(size=8)
    manifest = _build_store(tmp_path, documents, embeddings, "digest")
    store = _chroma(tmp_path, manifest["collection"], embeddings, create=False)
    retrieval = Retrieval(store, topic="body")
    rankings = retrieval.compare("inventory", 5)

    for results in rankings.values():
        assert results
        assert all(doc.metadata["topic"] == "body" for doc in results)
    assert rankings["bm25"] == [documents[0]]
    assert len(Retrieval(store).search("inventory", k=5)) == len(documents)


def test_auto_promotes_an_exact_decorator_option_in_a_section_title(monkeypatch):
    generic = Document(page_content="General models", metadata={"section_id": "generic", "title": "Response models"})
    exact = Document(page_content="Explain defaults", metadata={
        "section_id": "exact", "title": "Use the response_model_exclude_unset parameter",
    })
    store = Mock()
    store.similarity_search.return_value = [generic]
    retrieval = Retrieval(store)
    monkeypatch.setattr(retrieval, "_bm25", lambda *args, **kwargs: [generic, exact])
    question = "Viết file Python cho GET /reports và bật response_model_exclude_unset."

    assert retrieval.search(question, k=1) == [exact]
    assert retrieval.search(question, k=1, strategy="vector") == [generic]


def test_auto_prefers_a_single_upload_example_for_a_named_multipart_field(monkeypatch):
    single = Document(
        page_content="~~~python\ndef accept(document: UploadFile): ...\n~~~",
        metadata={"section_id": "single", "topic": "request-files", "title": "File Parameters with UploadFile"},
    )
    multiple = Document(
        page_content="~~~python\ndef accept(documents: list[UploadFile]): ...\n~~~",
        metadata={"section_id": "multiple", "topic": "request-files", "title": "Multiple File Uploads"},
    )
    store = Mock()
    store.similarity_search.return_value = [multiple, single]
    retrieval = Retrieval(store)
    monkeypatch.setattr(retrieval, "_bm25", lambda *args, **kwargs: [multiple, single])
    assert retrieval.search("Viết file Python nhận multipart trường document bằng UploadFile.", k=1) == [single]
    assert retrieval.search("Viết file Python nhận nhiều tệp multipart trường documents bằng UploadFile.", k=1) == [multiple]
