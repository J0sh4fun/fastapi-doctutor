"""Prepare a minimal private Space payload from checked-in code and the cached archive."""

import json
from pathlib import Path
from shutil import copyfile
from zipfile import ZipFile

from fastapi_doctutor.corpus import FASTAPI_VERSION, load_sections

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
CASE_IDS = ("d01", "d11")


def main() -> None:
    archive_path = ROOT / "data" / "fastapi" / f"{FASTAPI_VERSION}.zip"
    sections = load_sections(archive_path)
    rows = (json.loads(line) for line in (ROOT / "evaluation" / "dev_v02.jsonl").read_text(encoding="utf-8").splitlines())
    cases = {row["id"]: row for row in rows if row["id"] in CASE_IDS}
    payload = ROOT / "data" / "zerogpu-smoke"
    package = payload / "fastapi_doctutor"
    package.mkdir(parents=True, exist_ok=True)
    for name in ("README.md", "requirements.txt", "app.py", "smoke.py"):
        copyfile(HERE / name, payload / name)
    for name in ("__init__.py", "question.py", "code_validation.py"):
        copyfile(ROOT / "src" / "fastapi_doctutor" / name, package / name)
    data = {
        "cases": [cases[case_id] for case_id in CASE_IDS],
        "passages": [{"text": section.page_content, **section.metadata} for section in sections],
    }
    (payload / "corpus.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    with ZipFile(archive_path) as archive:
        (payload / "FASTAPI-LICENSE").write_bytes(archive.read(f"fastapi-{FASTAPI_VERSION}/LICENSE"))
    print(f"Prepared {len(sections)} passages and {len(cases)} development cases in {payload}")


if __name__ == "__main__":
    main()
