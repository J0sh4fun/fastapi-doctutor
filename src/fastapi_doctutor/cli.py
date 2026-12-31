"""Commands for indexing, inspecting sources, and asking FastAPI questions."""

import argparse
import os
import sys
from io import TextIOWrapper
from pathlib import Path
from time import perf_counter
from zipfile import BadZipFile

import httpx
from chromadb.errors import ChromaError
from ollama import ResponseError

from .corpus import get_archive, load_sections
from .portable import PortableStore
from .rag import DEFAULT_OLLAMA_URL, answer_question, build_index, cited_passages, open_index
from .retrieval import ANSWER_TOP_K, DEFAULT_STRATEGY, STRATEGIES, Retrieval


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, TextIOWrapper):
            stream.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="FastAPI DocTutor")
    parser.add_argument("--data-dir", type=Path, default=Path(os.getenv("DOCTUTOR_DATA_DIR", "data")))
    parser.add_argument(
        "--ollama-url", default=os.getenv("OLLAMA_HOST") or DEFAULT_OLLAMA_URL
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("index", help="Lập chỉ mục tài liệu FastAPI")
    for command, default_k in (("search", 5), ("ask", ANSWER_TOP_K)):
        subparser = commands.add_parser(command)
        subparser.add_argument("question")
        subparser.add_argument("--top-k", type=int, default=default_k)
        subparser.add_argument("--retriever", choices=STRATEGIES, default=DEFAULT_STRATEGY)
    args = parser.parse_args()

    try:
        started = perf_counter()
        if args.command == "index":
            info = build_index(args.data_dir, args.ollama_url)
            print(
                f"FastAPI {info['fastapi_version']} | {info['section_count']} đoạn | "
                f"thêm {info['added_count']} | {perf_counter() - started:.2f} giây"
            )
            return 0

        if not args.question.strip() or args.top_k < 1:
            parser.error("Cần câu hỏi có nội dung và --top-k lớn hơn 0.")
        store = (
            PortableStore(load_sections(get_archive(args.data_dir)))
            if args.command == "search" and args.retriever == "bm25"
            else open_index(args.data_dir, args.ollama_url)
        )
        sections = Retrieval(store).search(
            args.question.strip(), strategy=args.retriever, k=args.top_k
        )
        retrieved = perf_counter()
        sources = list(enumerate(sections, 1))
        if args.command == "ask":
            answer = answer_question(args.question, sections, args.ollama_url)
            print(answer)
            sources = cited_passages(answer, sections)
            print(f"\nSinh câu trả lời: {perf_counter() - retrieved:.2f} giây")
        print(f"Truy xuất và mở chỉ mục: {retrieved - started:.2f} giây")
        for number, section in sources:
            metadata = section.metadata
            print(f"\n[{number}] {metadata['section_id']} · FastAPI {metadata['fastapi_version']}")
            print(metadata["source_url"])
            if args.command == "search":
                print(section.page_content[:350].strip())
        return 0
    except (BadZipFile, ChromaError, httpx.HTTPError, KeyError, OSError, ResponseError, ValueError) as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
