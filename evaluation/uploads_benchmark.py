"""Reproducible acceptance run for local document uploads using real Ollama models."""

import argparse
import json
import re
from dataclasses import asdict, dataclass
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from docx import Document
from openpyxl import Workbook
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from fastapi_doctutor.rag import INSUFFICIENT_EVIDENCE
from fastapi_doctutor.runtime import ollama_urls
from fastapi_doctutor.uploads import UploadLibrary


def fixtures() -> dict[str, bytes]:
    pdf = PdfWriter()
    for lines in (
        ("Backup retention is 37 days.", "The backup test starts at 06:15 UTC."),
        ("The Nimbus gateway uses port 8462.", "The Orion warranty lasts 28 months."),
    ):
        page = pdf.add_blank_page(width=520, height=420)
        font = DictionaryObject({NameObject(key): NameObject(value) for key, value in {
            "/Type": "/Font", "/Subtype": "/Type1", "/BaseFont": "/Helvetica",
        }.items()})
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 20 TL 30 370 Td ({lines[0]}) Tj T* ({lines[1]}) Tj ET".encode("ascii"))
        page[NameObject("/Contents")] = pdf._add_object(stream)
    pdf_bytes = BytesIO()
    pdf.write(pdf_bytes)

    letter = Document()
    for title, body in (
        ("Hành lý", "Hành lý ký gửi được mang tối đa 24 kg."),
        ("Đổi vé", "Phí đổi vé là 570000 đồng cho mỗi lượt."),
        ("Phòng họp", "Phòng họp Mây có sức chứa tối đa 46 người."),
        ("Đăng ký", "Chương trình Nắng nhận đăng ký đến ngày 19 tháng 8."),
    ):
        letter.add_heading(title, level=1)
        letter.add_paragraph(body)
    letter_bytes = BytesIO()
    letter.save(letter_bytes)

    html = """<!doctype html><html lang="vi"><meta charset="utf-8"><body>
      <h2>Thư viện</h2><p>Thư viện Sao Biển mở cửa lúc 09:35.</p>
      <h2>Xe buýt</h2><p>Chuyến xe buýt tuyến Hoa Hồng rời bến lúc 18:25.</p>
      <h2>Mượn sách</h2><p>Mỗi thẻ được mượn tối đa 13 cuốn sách.</p>
      <h2>Đổi sách</h2><p>Quầy đổi sách nằm ở tầng 7.</p>
    </body></html>"""

    book = Workbook()
    book.active.title = "Kho hàng"
    book.active.append(["Sản phẩm", "Tồn kho"])
    book.active.append(["Bút Lam", 134])
    book.active.append(["Giấy Trúc", 216])
    rates = book.create_sheet("Bảng giá")
    rates.append(["Gói dịch vụ", "Giá (VNĐ)"])
    rates.append(["Gói Kim Sa", 482000])
    rates.append(["Gói Bạc Hà", 395000])
    book_bytes = BytesIO()
    book.save(book_bytes)
    return {"Operations.pdf": pdf_bytes.getvalue(), "Quy định.docx": letter_bytes.getvalue(),
            "Dịch vụ.html": html.encode("utf-8"), "Danh mục.xlsx": book_bytes.getvalue()}


@dataclass(frozen=True)
class Case:
    question: str
    expected: tuple[str, ...] = ()
    locations: tuple[tuple[str, str], ...] = ()


BACKUP = ("Operations.pdf", "Trang 1")
TECH = ("Operations.pdf", "Trang 2")
CASES = [
    Case("Bản sao lưu được giữ bao nhiêu ngày?", ("37",), (BACKUP,)),
    Case("Bài kiểm thử sao lưu bắt đầu lúc mấy giờ UTC?", ("06:15",), (BACKUP,)),
    Case("Cổng kết nối của gateway Nimbus là số bao nhiêu?", ("8462",), (TECH,)),
    Case("Orion được bảo hành bao nhiêu tháng?", ("28",), (TECH,)),
    Case("Hành lý ký gửi tối đa bao nhiêu kg?", ("24",), (("Quy định.docx", "Hành lý"),)),
    Case("Mỗi lượt đổi vé phải trả phí bao nhiêu đồng?", ("570000",), (("Quy định.docx", "Đổi vé"),)),
    Case("Phòng họp Mây chứa tối đa bao nhiêu người?", ("46",), (("Quy định.docx", "Phòng họp"),)),
    Case("Chương trình Nắng nhận đăng ký đến ngày nào?", ("19", "8"), (("Quy định.docx", "Đăng ký"),)),
    Case("Thư viện Sao Biển mở cửa lúc mấy giờ?", ("09:35",), (("Dịch vụ.html", "Thư viện"),)),
    Case("Xe buýt tuyến Hoa Hồng rời bến lúc nào?", ("18:25",), (("Dịch vụ.html", "Xe buýt"),)),
    Case("Mỗi thẻ mượn được tối đa bao nhiêu cuốn sách?", ("13",), (("Dịch vụ.html", "Mượn sách"),)),
    Case("Quầy đổi sách ở tầng mấy?", ("7",), (("Dịch vụ.html", "Đổi sách"),)),
    Case("Theo kho hàng, còn bao nhiêu Bút Lam?", ("134",), (("Danh mục.xlsx", "Kho hàng!A2:B2"),)),
    Case("Theo kho hàng, còn bao nhiêu Giấy Trúc?", ("216",), (("Danh mục.xlsx", "Kho hàng!A3:B3"),)),
    Case("Bảng giá ghi Gói Kim Sa bao nhiêu đồng?", ("482000",), (("Danh mục.xlsx", "Bảng giá!A2:B2"),)),
    Case("Bảng giá ghi Gói Bạc Hà bao nhiêu đồng?", ("395000",), (("Danh mục.xlsx", "Bảng giá!A3:B3"),)),
    Case("Phí đổi vé và giá Gói Bạc Hà lần lượt là bao nhiêu?", ("570000", "395000"),
         (("Quy định.docx", "Đổi vé"), ("Danh mục.xlsx", "Bảng giá!A3:B3"))),
    Case("Thư viện Sao Biển mở cửa lúc mấy giờ và bản sao lưu giữ bao nhiêu ngày?", ("09:35", "37"),
         (("Dịch vụ.html", "Thư viện"), BACKUP)),
    Case("Phòng họp Mây chứa bao nhiêu người và kho còn bao nhiêu Bút Lam?", ("46", "134"),
         (("Quy định.docx", "Phòng họp"), ("Danh mục.xlsx", "Kho hàng!A2:B2"))),
    Case("Cổng của gateway Nimbus và tầng của quầy đổi sách là số mấy?", ("8462", "7"),
         (TECH, ("Dịch vụ.html", "Đổi sách"))),
    Case("Thư viện Sao Biển đóng cửa lúc mấy giờ?"),
    Case("Mật khẩu mặc định của gateway Nimbus là gì?"),
    Case("Phí hủy vé là bao nhiêu?"),
    Case("Gói Ngọc Bích giá bao nhiêu?"),
]


def _numbers(text: str) -> set[str]:
    text = re.sub(r"(?<=\d)[., ](?=\d{3}\b)", "", text)
    return {item.lstrip("0") for item in re.findall(r"\d+:\d+|\d+", text)}


def _correct(case: Case, answer: str, cited: list[tuple[str, str]]) -> bool:
    if not case.locations:
        return answer == INSUFFICIENT_EVIDENCE and not cited
    # Normalize each expected value on its own so 46 and 134 are not read as 46 134.
    expected_numbers = {number for label in case.expected for number in _numbers(label)}
    return set(case.locations) == set(cited) and expected_numbers.issubset(_numbers(answer))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    ingestion = {}

    def record() -> dict:
        summary = {
            "hit_at_5": sum(row["hit"] for row in rows if row["expected"]),
            "correct_with_source": sum(row["passed"] for row in rows if row["expected"]),
            "insufficient": sum(row["passed"] for row in rows if not row["expected"]),
        }
        args.output.write_text(json.dumps({"summary": summary, "ingestion_seconds": ingestion, "cases": rows},
                                          ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return summary

    with TemporaryDirectory(prefix="uploads-eval-", dir=args.output.parent.resolve(), ignore_cleanup_errors=True) as temp:
        directory = Path(temp)
        library = UploadLibrary.ollama(directory, *ollama_urls())
        for name, content in fixtures().items():
            start = perf_counter()
            library.add(name, content)
            ingestion[name] = round(perf_counter() - start, 3)
        library = UploadLibrary.ollama(directory, *ollama_urls())
        generated_from = []
        generate = library.generate

        def capture(question, sources):
            generated_from.extend(sources)
            return generate(question, sources)

        library.generate = capture
        for index, case in enumerate(CASES, 1):
            generated_from.clear()
            start = perf_counter()
            answer, sources = library.ask(case.question)
            seconds = round(perf_counter() - start, 3)
            expected = set(case.locations)
            ranked = [(source.name, source.location) for source in generated_from]
            cited = [(source.name, source.location) for source in sources]
            hit = expected.issubset(ranked)
            passed = _correct(case, answer, cited)
            rows.append(asdict(case) | {"retrieved": ranked, "cited": cited, "answer": answer, "seconds": seconds,
                                       "hit": hit, "passed": passed})
            record()
            print(f"{index}/{len(CASES)} {'OK' if passed else 'FAIL'} {seconds:.1f}s", flush=True)
    summary = record()
    print(summary, flush=True)
    if summary["hit_at_5"] < 17 or summary["correct_with_source"] < 17 or summary["insufficient"] != 4:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
