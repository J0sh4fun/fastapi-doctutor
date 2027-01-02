"""Extract text with source locations from supported local uploads."""

from collections.abc import Iterator
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

FORMATS = (".pdf", ".docx", ".html", ".htm", ".xlsx")
MAX_FILE_BYTES = 20 * 1024**2
MAX_EXPANDED_BYTES = 100 * 1024**2
MAX_CHUNKS = 2_000
CHUNK_SIZE = 1_600
XLSX_INDEX_FORMAT = "xlsx-column-labels-v2"


class DocumentError(ValueError):
    """An upload could not be ingested as a supported document."""


@dataclass(frozen=True)
class Excerpt:
    location: str
    text: str


def _pdf(data: bytes) -> Iterator[Excerpt]:
    from pypdf import PdfReader

    if not data.lstrip().startswith(b"%PDF-"):
        raise DocumentError("Tệp không có định dạng PDF.")
    reader = PdfReader(BytesIO(data))
    if reader.is_encrypted:
        raise DocumentError("PDF được bảo vệ bằng mật khẩu.")
    for number, page in enumerate(reader.pages, 1):
        yield Excerpt(f"Trang {number}", page.extract_text() or "")


def _docx(data: bytes) -> Iterator[Excerpt]:
    from docx import Document
    from docx.text.paragraph import Paragraph

    heading = "Nội dung"
    paragraphs: list[str] = []
    table_number = 0
    for item in Document(BytesIO(data)).iter_inner_content():
        if isinstance(item, Paragraph):
            style = item.style.name if item.style else ""
            if style.startswith("Heading") and item.text.strip():
                yield Excerpt(heading, "\n".join(paragraphs))
                paragraphs.clear()
                heading = item.text.strip()
            else:
                paragraphs.append(item.text)
        else:
            yield Excerpt(heading, "\n".join(paragraphs))
            paragraphs.clear()
            table_number += 1
            rows = [" | ".join(cell.text.strip() for cell in row.cells) for row in item.rows]
            if rows:
                body = "\n".join(rows)
                yield Excerpt(f"{heading} · Bảng {table_number}", body)
    yield Excerpt(heading, "\n".join(paragraphs))


def _html(data: bytes) -> Iterator[Excerpt]:
    from bs4 import BeautifulSoup, NavigableString, Tag

    soup = BeautifulSoup(data, "html.parser")
    if soup.find() is None:
        raise DocumentError("Tệp không có nội dung HTML.")
    for element in reversed(soup.select("script, style, noscript, template, nav, head, iframe, [hidden]")):
        element.decompose()
    root = soup.body or soup
    heading = "Nội dung"
    parts: list[str] = []
    headings = {f"h{level}" for level in range(1, 7)}
    for node in root.descendants:
        if isinstance(node, Tag) and node.name in headings:
            yield Excerpt(heading, " ".join(parts))
            parts.clear()
            heading = node.get_text(" ", strip=True) or "Nội dung"
        elif isinstance(node, Tag) and node.name in {"div", "p", "li", "br", "tr", "pre"}:
            parts.append("\n")
        elif isinstance(node, Tag) and node.name in {"td", "th"}:
            parts.append("|")
        elif type(node) is NavigableString and node.strip() and not any(
            parent.name in headings for parent in node.parents
        ):
            parts.append(node.strip())
    yield Excerpt(heading, " ".join(parts))


def _xlsx(data: bytes) -> Iterator[Excerpt]:
    from openpyxl import load_workbook
    from openpyxl.utils import get_column_letter

    workbook = load_workbook(BytesIO(data), read_only=True, data_only=True, keep_links=False)
    try:
        for sheet in workbook.worksheets:
            headers: dict[int, str] = {}
            pending_header: dict[int, str] = {}
            title = ""
            sheet.reset_dimensions()
            for row_number, row in enumerate(sheet.iter_rows(values_only=True), 1):
                if row_number > 10_000 or len(row) > 200:
                    raise DocumentError(f"Sheet {sheet.title} vượt giới hạn 200 cột hoặc 10.000 dòng.")
                values = {
                    index: value
                    for index, value in enumerate(row, 1) if value is not None and value != ""
                }
                if not values:
                    continue
                if not title and not pending_header and len(values) == 1:
                    first_value = next(iter(values.values()))
                    if isinstance(first_value, str):
                        title = " ".join(first_value.split())[:150]
                is_label_row = len(values) >= 2 and all(isinstance(value, str) for value in values.values())
                labels = headers
                if not headers and is_label_row and not pending_header:
                    # Report titles and preamble notes usually occupy a single cell.
                    pending_header = {column: " ".join(str(value).split())[:150] for column, value in values.items()}
                elif not headers and pending_header:
                    sparse = max(pending_header) - min(pending_header) + 1 > len(pending_header)
                    if sparse and is_label_row and len(values) > len(pending_header) and pending_header.keys() <= values.keys():
                        # A sparse row above denser labels gives those columns their group names.
                        headers = {}
                        group = ""
                        for column, value in values.items():
                            group = pending_header.get(column, group)
                            label = " ".join(str(value).split())
                            headers[column] = f"{group} / {label}"[:150] if group else label[:150]
                    else:
                        headers = pending_header
                        labels = headers
                left = get_column_letter(next(iter(values)))
                right = get_column_letter(next(reversed(values)))
                cells = f"{left}{row_number}"
                if left != right:
                    cells += f":{right}{row_number}"
                fields = [f"{sheet.title} · {title}" if title else sheet.title] if labels else []
                for column, value in values.items():
                    cell = f"{get_column_letter(column)}{row_number}"
                    label = f" ({labels[column]})" if column in labels else ""
                    fields.append(f"{cell}{label}: {value}")
                yield Excerpt(f"{sheet.title}!{cells}", "\n".join(fields))
    finally:
        workbook.close()


def read_excerpts(name: str, data: bytes) -> list[Excerpt]:
    """Bound the size of individual passages without crossing source locations."""
    if len(data) > MAX_FILE_BYTES:
        raise DocumentError("Tệp vượt giới hạn 20 MB.")
    suffix = Path(name).suffix.lower()
    readers = {".pdf": _pdf, ".docx": _docx, ".html": _html, ".htm": _html, ".xlsx": _xlsx}
    if suffix not in readers:
        raise DocumentError("Chọn tệp PDF, DOCX, HTML hoặc XLSX.")
    results = []
    try:
        if suffix in (".docx", ".xlsx"):
            with ZipFile(BytesIO(data)) as archive:
                expected = "word/document.xml" if suffix == ".docx" else "xl/workbook.xml"
                if expected not in archive.namelist():
                    raise DocumentError(f"Tệp không có định dạng {suffix[1:].upper()}.")
                if sum(item.file_size for item in archive.infolist()) > MAX_EXPANDED_BYTES:
                    raise DocumentError("Tệp vượt giới hạn 100 MB sau khi giải nén.")
        for block in readers[suffix](data):
            remaining = block.text.strip()
            while remaining:
                end = min(len(remaining), CHUNK_SIZE)
                if end < len(remaining):
                    boundary = max(remaining.rfind("\n", 0, end), remaining.rfind(" ", 0, end))
                    if boundary > end // 2:
                        end = boundary
                results.append(Excerpt(block.location, remaining[:end].strip()))
                if len(results) > MAX_CHUNKS:
                    raise DocumentError("Tài liệu vượt giới hạn 2.000 đoạn trích.")
                remaining = remaining[end:].lstrip()
    except DocumentError:
        raise
    except ImportError as exc:
        raise DocumentError("Cài gói tùy chọn uploads để đọc tài liệu.") from exc
    except Exception as exc:
        raise DocumentError("Không đọc được tệp. Kiểm tra định dạng và nội dung.") from exc
    if not results:
        raise DocumentError("Tệp không có văn bản đọc được." + (" PDF scan cần OCR." if suffix == ".pdf" else ""))
    return results
