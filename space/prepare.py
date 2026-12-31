"""Stage the exact files needed to reproduce the private Gradio Space."""

import argparse
import os
from pathlib import Path
from shutil import copyfile
from zipfile import ZipFile

from fastapi_doctutor.corpus import FASTAPI_VERSION, TOPICS
from fastapi_doctutor.portable import CORPUS_FILE, VECTORS_FILE, prepare_corpus, read_corpus, read_vectors

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, default=ROOT / "data" / "portable")
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "space-beta")
    parser.add_argument("--encoder-only", action="store_true", help="Tạo gói tạm cho Space dựng vector riêng tư")
    args = parser.parse_args()
    data_dir = Path(os.getenv("DOCTUTOR_DATA_DIR") or ROOT / "data")
    if args.encoder_only:
        prepare_corpus(args.index, data_dir)
    documents, digest = read_corpus(args.index)
    if not args.encoder_only:
        read_vectors(args.index, documents, digest)
    if {doc.metadata["topic"] for doc in documents} != set(TOPICS):
        raise ValueError("Cần chỉ mục đầy đủ 10 chủ đề beta.")
    payload = args.output
    package = payload / "fastapi_doctutor"
    prepared_index = payload / "data" / "portable"
    package.mkdir(parents=True, exist_ok=True)
    prepared_index.mkdir(parents=True, exist_ok=True)
    config = (ROOT / "space" / "README.md").read_text(encoding="utf-8")
    if args.encoder_only:
        config = "\n".join(line for line in config.splitlines() if not line.startswith("  - Qwen/Qwen3-4B")) + "\n"
    (payload / "README.md").write_text(config, encoding="utf-8")
    entry = ROOT / "space" / "embed_app.py" if args.encoder_only else ROOT / "gradio_app.py"
    copyfile(entry, payload / "gradio_app.py")
    for path in (ROOT / "src" / "fastapi_doctutor").glob("*.py"):
        copyfile(path, package / path.name)
    for name in (CORPUS_FILE,) if args.encoder_only else (CORPUS_FILE, VECTORS_FILE):
        copyfile(args.index / name, prepared_index / name)
    with ZipFile(data_dir / "fastapi" / f"{FASTAPI_VERSION}.zip") as archive:
        (payload / "FASTAPI-LICENSE").write_bytes(archive.read(f"fastapi-{FASTAPI_VERSION}/LICENSE"))

    copyfile(ROOT / "space" / "requirements.txt", payload / "requirements.txt")
    print(f"Prepared the Space payload in {payload} ({len(documents)} sections).")


if __name__ == "__main__":
    main()
