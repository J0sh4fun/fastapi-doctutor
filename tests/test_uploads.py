import json
import sqlite3
from io import BytesIO

import pytest
from langchain_core.embeddings import Embeddings

from fastapi_doctutor.document_readers import DocumentError, read_excerpts
from fastapi_doctutor.rag import INSUFFICIENT_EVIDENCE
from fastapi_doctutor.uploads import UploadLibrary

pytest.importorskip("bs4")
pytest.importorskip("pypdf")
pytest.importorskip("docx")
pytest.importorskip("openpyxl")

from evaluation.uploads_benchmark import CASES, _correct, fixtures
from openpyxl import Workbook
from pypdf import PdfWriter


class TestEmbeddings(Embeddings):
    __test__ = False

    def embed_query(self, text):
        return [1.0, 0.0] if "phụ cấp" in text.casefold() else [0.0, 1.0]

    def embed_documents(self, texts):
        return [self.embed_query(text) for text in texts]


def test_document_readers_provide_source_locations():
    samples = fixtures()
    expected = {
        "Operations.pdf": ("Trang 2", "8462"),
        "Quy định.docx": ("Đổi vé", "570000"),
        "Dịch vụ.html": ("Xe buýt", "18:25"),
        "Danh mục.xlsx": ("Bảng giá!A3:B3", "395000"),
    }
    for name, (location, value) in expected.items():
        assert any(item.location == location and value in item.text for item in read_excerpts(name, samples[name]))
    blocks = read_excerpts("test.html", b"<h1>Policy</h1><script>secret()</script><p>Public <strong>info</strong></p>")
    assert [item.text for item in blocks] == ["Public info"]
    with pytest.raises(DocumentError, match="định dạng PDF"):
        read_excerpts("renamed.pdf", samples["Dịch vụ.html"])
    blank = BytesIO()
    pdf = PdfWriter()
    pdf.add_blank_page(width=100, height=100)
    pdf.write(blank)
    with pytest.raises(DocumentError, match="OCR"):
        read_excerpts("scan.pdf", blank.getvalue())


def test_replace_retry_restart_and_delete(tmp_path, monkeypatch):
    def answer(question, sources):
        return json.dumps({"answer": sources[0].text, "citations": [1]})

    library = UploadLibrary(tmp_path, TestEmbeddings(), answer)
    old = "<p>Phụ cấp là 42 đồng</p>".encode()
    new = "<p>Phụ cấp là 57 đồng</p>".encode()
    assert library.add("policy.html", old)
    assert not library.add("policy.html", old)
    _, sources = library.ask("Phụ cấp là bao nhiêu?")
    assert len(sources) == 1 and "42" in sources[0].text
    prior_source = sources[0].id
    real_add = library.store.add_documents

    def interrupted(*args, **kwargs):
        real_add(*args, **kwargs)
        raise TimeoutError

    with monkeypatch.context() as patch:
        patch.setattr(library.store, "add_documents", interrupted)
        with pytest.raises(TimeoutError):
            library.add("policy.html", new)
    assert library.source(prior_source) is not None
    assert len(library.store.get()["ids"]) == 1
    assert library.add("policy.html", new)
    reopened = UploadLibrary(tmp_path, TestEmbeddings(), answer)
    assert reopened.choices() == [("policy.html", "policy.html")]
    assert "57" in reopened.ask("Phụ cấp là bao nhiêu?")[0]
    assert reopened.source(prior_source) is None
    current_source = reopened.ask("Phụ cấp là bao nhiêu?")[1][0].id

    def delayed_cleanup(**kwargs):
        raise TimeoutError

    with monkeypatch.context() as patch:
        patch.setattr(reopened.store, "delete", delayed_cleanup)
        assert reopened.delete("policy.html")
    assert reopened.choices() == []
    assert reopened.source(current_source) is None
    assert reopened.ask("Phụ cấp là bao nhiêu?") == (INSUFFICIENT_EVIDENCE, [])
    after_cleanup = UploadLibrary(tmp_path, TestEmbeddings(), answer)
    assert after_cleanup.store.get()["ids"] == []


def test_invalid_source_reference_withholds_answer(tmp_path):
    library = UploadLibrary(tmp_path, TestEmbeddings(), lambda *_: '{"answer":"42","citations":[2]}')
    library.add("policy.html", b"<p>42</p>")
    assert library.ask("Giá trị bao nhiêu?") == (INSUFFICIENT_EVIDENCE, [])


def test_benchmark_scores_separate_values_and_requires_each_source():
    case = CASES[18]
    assert _correct(case, "Phòng chứa 46 người và còn 134 Bút Lam", list(case.locations))
    assert not _correct(case, "Phòng chứa 46 người và còn 134 Bút Lam", list(case.locations[:1]))


def test_spreadsheet_rows_keep_headers_below_a_title_and_group_labels():
    book = Workbook()
    sheet = book.active
    sheet.title = "Output"
    sheet.append(["Transport energy intensities"])
    sheet.append(["This worksheet contains two tables"])
    sheet.append(["Passenger", None, "Freight", None])
    sheet.append(["Year", "Distance (passenger km)", "Year", "Distance (tonne km)"])
    sheet.append([1970, 365.4, 1970, 85])
    data = BytesIO()
    book.save(data)
    rows = read_excerpts("distance.xlsx", data.getvalue())
    row = next(item for item in rows if item.location == "Output!A5:D5")
    assert row.text.startswith("Output · Transport energy intensities")
    assert "B5 (Passenger / Distance (passenger km)): 365.4" in row.text
    assert "D5 (Freight / Distance (tonne km)): 85" in row.text


def test_uploading_the_same_old_workbook_refreshes_its_index(tmp_path):
    with sqlite3.connect(tmp_path / "catalog.sqlite3") as db:
        db.execute("CREATE TABLE uploads (name_key TEXT PRIMARY KEY, name TEXT NOT NULL, digest TEXT NOT NULL, "
                   "revision TEXT NOT NULL UNIQUE, original BLOB NOT NULL)")
    library = UploadLibrary(tmp_path, TestEmbeddings(), lambda *_: "")
    data = fixtures()["Danh mục.xlsx"]
    name = "Danh mục.xlsx"
    assert library.add(name, data)
    old_ids = set(library.store.get()["ids"])
    with sqlite3.connect(library.catalog) as db:
        db.execute("UPDATE uploads SET index_format = 'v1'")
    assert library.add(name, data)
    assert not library.add(name, data)
    assert old_ids.isdisjoint(library.store.get()["ids"])


def test_upload_retrieval_uses_english_terms_and_source_headings(tmp_path):
    library = UploadLibrary(tmp_path, TestEmbeddings(), lambda *_: "", search_terms=lambda _: "Quotation")
    library.add("manual.html", b"<h1>Quotation</h1><p>Use the blue format.</p><h1>Furniture</h1><p>Use the red format.</p>")
    top = library.retrieve("Định dạng cho đoạn trích dẫn?", k=1)
    assert top[0].location == "Quotation"


def test_upload_retrieval_falls_back_if_search_terms_fail(tmp_path):
    def fail(_question):
        raise TimeoutError

    library = UploadLibrary(tmp_path, TestEmbeddings(), lambda *_: "", search_terms=fail)
    library.add("policy.html", b"<h1>Policy</h1><p>Use option A.</p>")
    assert library.retrieve("Dùng lựa chọn nào?")[0].location == "Policy"
