"""Load a fixed snapshot of the English FastAPI tutorial."""

import posixpath
import re
from collections.abc import Mapping
from pathlib import Path, PurePosixPath
from shutil import copyfileobj
from tempfile import NamedTemporaryFile
from urllib.request import urlopen
from zipfile import ZipFile

from langchain_core.documents import Document
from markdown_it import MarkdownIt

FASTAPI_VERSION = "0.128.0"
ARCHIVE_URL = (
    "https://codeload.github.com/fastapi/fastapi/zip/refs/tags/"
    f"{FASTAPI_VERSION}"
)
TUTORIAL = "docs/en/docs/tutorial"
CORE_TOPICS = {
    "path-params": "path-params.md",
    "query-params": "query-params.md",
    "body": "body.md",
    "response-model": "response-model.md",
    "dependencies": "dependencies/index.md",
    "handling-errors": "handling-errors.md",
}
TOPICS = {
    **CORE_TOPICS,
    "testing": "testing.md",
    "bigger-applications": "bigger-applications.md",
    "cors": "cors.md",
    "request-files": "request-files.md",
}
TOPIC_LABELS = {
    "all": "Tất cả",
    "path-params": "Tham số đường dẫn",
    "query-params": "Tham số truy vấn",
    "body": "Dữ liệu yêu cầu",
    "response-model": "Mô hình phản hồi",
    "dependencies": "Dependency",
    "handling-errors": "Xử lý lỗi",
    "testing": "Kiểm thử",
    "bigger-applications": "Cấu trúc dự án và APIRouter",
    "cors": "CORS",
    "request-files": "Tải tệp lên",
}
ANCHOR = re.compile(r"\s+\{\s*#([\w-]+)\s*\}$")
SNIPPET = re.compile(
    r"^(?P<indent>[ \t]*)\{\*[ \t]+(?P<path>\S+?\.py)(?:[ \t]+.*?)?[ \t]+\*\}[ \t]*$",
    re.MULTILINE,
)


def get_archive(data_dir: Path) -> Path:
    """Download once and publish the cache only after the download completes."""
    archive_path = data_dir / "fastapi" / f"{FASTAPI_VERSION}.zip"
    if archive_path.is_file():
        return archive_path

    archive_path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=archive_path.parent, delete=False) as temp:
        temp_path = Path(temp.name)
        try:
            with urlopen(ARCHIVE_URL, timeout=60) as response:
                copyfileobj(response, temp)
            temp.close()
            with ZipFile(temp_path) as archive:
                archive.getinfo(f"fastapi-{FASTAPI_VERSION}/{TUTORIAL}/query-params.md")
            temp_path.replace(archive_path)
        finally:
            temp.close()
            temp_path.unlink(missing_ok=True)
    return archive_path


def _inline_examples(markdown: str, archive: ZipFile, root: str) -> str:
    def expand(match: re.Match[str]) -> str:
        # FastAPI snippet paths are relative to the MkDocs build, not the page.
        relative_path = re.sub(r"^(?:\.\./)+", "", match["path"])
        source = posixpath.normpath(relative_path)
        if not source.startswith("docs_src/") or source != relative_path:
            raise ValueError(f"Unexpected FastAPI example path: {match['path']}")
        code = archive.read(f"{root}/{source}").decode("utf-8").rstrip()
        indent = match["indent"]
        fence = "~" * max(3, 1 + max(map(len, re.findall(r"~+", code)), default=0))
        return "\n".join(
            f"{indent}{line}" if line else ""
            for line in (f"{fence}python", *code.splitlines(), fence)
        )

    return SNIPPET.sub(expand, markdown)


def _split_page(markdown: str, topic: str, path: str) -> list[Document]:
    tokens = MarkdownIt("commonmark").parse(markdown)
    headings = [
        (token.map[0], token.map[1], int(token.tag[1]), tokens[i + 1].content)
        for i, token in enumerate(tokens)
        if token.type == "heading_open" and token.level == 0 and token.map
    ]
    lines = markdown.splitlines()
    documents = []
    parents: list[tuple[int, str]] = []
    for i, (start, body_start, depth, heading) in enumerate(headings):
        anchor = ANCHOR.search(heading)
        if anchor is None:
            raise ValueError(f"Expected a FastAPI section anchor in {path}:{start + 1}")
        title = heading[: anchor.start()]
        end = headings[i + 1][0] if i + 1 < len(headings) else len(lines)
        parents = [(level, name) for level, name in parents if level < depth]
        parents.append((depth, title))
        body = "\n".join(lines[body_start:end]).strip()
        if not body:
            continue

        anchor_id = anchor[1]
        documents.append(
            Document(
                page_content=" > ".join(name for _, name in parents) + "\n\n" + body,
                metadata={
                    "fastapi_version": FASTAPI_VERSION,
                    "topic": topic,
                    "section_id": f"{topic}#{anchor_id}",
                    "title": title,
                    "source_path": path,
                    "source_url": (
                        "https://github.com/fastapi/fastapi/blob/"
                        f"{FASTAPI_VERSION}/{path}#L{start + 1}"
                    ),
                    "docs_url": f"https://fastapi.tiangolo.com/tutorial/{topic}/#{anchor_id}",
                },
            )
        )
    if not documents:
        raise ValueError(f"No sections found in {path}")
    return documents


def load_sections(archive_path: Path, *, topics: Mapping[str, str] = TOPICS) -> list[Document]:
    """Keep each section and its Python examples in the same passage."""
    root = f"fastapi-{FASTAPI_VERSION}"
    documents = []
    with ZipFile(archive_path) as archive:
        for topic, filename in topics.items():
            path = str(PurePosixPath(TUTORIAL) / filename)
            markdown = archive.read(f"{root}/{path}").decode("utf-8")
            sections = _split_page(markdown, topic, path)
            for section in sections:
                section.page_content = _inline_examples(section.page_content, archive, root)
            documents.extend(sections)
    return documents
