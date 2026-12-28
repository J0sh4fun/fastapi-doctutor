"""Compare retrievers on fixed questions and optionally record local model output."""

import argparse
import json
import os
import platform
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import httpx
from chromadb.errors import ChromaError
from ollama import Client, ResponseError

from fastapi_doctutor.rag import (
    CHAT_MODEL,
    DEFAULT_OLLAMA_URL,
    EMBEDDING_MODEL,
    INSUFFICIENT_EVIDENCE,
    answer_question,
    cited_passages,
    open_index,
)
from fastapi_doctutor.retrieval import ANSWER_TOP_K, DEFAULT_STRATEGY, STRATEGIES, Retrieval

TOP_K = 5
LIBRARIES = (
    "fastapi-doctutor", "chromadb", "fastapi", "httpx", "langchain-chroma",
    "langchain-core", "langchain-ollama", "markdown-it-py", "ollama", "pydantic",
    "pyflakes", "pytest", "rank-bm25", "streamlit",
)


def load_cases(path: Path) -> list[dict]:
    cases = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    if not cases or len({case["id"] for case in cases}) != len(cases):
        raise ValueError(f"Bộ câu hỏi trống hoặc trùng ID: {path}")
    return cases


def first_hit(sections: list[str], expected: list[str]) -> int | None:
    return next((rank for rank, section in enumerate(sections, 1) if section in expected), None)


def compare(cases: list[dict], retrieval: Retrieval) -> tuple[list[dict], dict]:
    rows = []
    context = {}
    for case in cases:
        question = case["question"]
        started = perf_counter()
        rankings = retrieval.compare(question, TOP_K)
        retrieval_seconds = round(perf_counter() - started, 4)
        context[case["id"]] = rankings
        methods = {}
        for name, ranking in rankings.items():
            ids = [doc.metadata["section_id"] for doc in ranking]
            methods[name] = {
                "section_ids": ids,
                "first_hit": first_hit(ids, case["expected_section_ids"]),
            }
        rows.append({
            "id": case["id"], "question": question, "retrieval": methods,
            "retrieval_seconds": retrieval_seconds,
        })
    return rows, context


def summarize(cases: list[dict], rows: list[dict]) -> dict:
    in_scope = {case["id"] for case in cases if case["expected_section_ids"]}
    code_cases = {case["id"] for case in cases if case.get("checks")}
    summary = {}
    for name in STRATEGIES:
        ranks = [
            row["retrieval"][name]["first_hit"] for row in rows if row["id"] in in_scope
        ]
        hits = [rank for rank in ranks if rank is not None]
        summary[name] = {
            "hits": len(hits),
            "total": len(ranks),
            "hit_at_5": round(len(hits) / len(ranks), 4) if ranks else None,
            "mrr_at_5": round(sum(1 / rank for rank in hits) / len(ranks), 4) if ranks else None,
            "code_context_hits": sum(
                1 for row in rows if row["id"] in code_cases
                and (row["retrieval"][name]["first_hit"] or TOP_K + 1) <= ANSWER_TOP_K
            ),
            "code_total": len(code_cases),
        }
    return summary


def collect_answers(
    cases: list[dict], rows: list[dict], rankings: dict, strategy: str, base_url: str,
    *, code_only: bool,
) -> None:
    for case, row in zip(cases, rows, strict=True):
        if not case.get("checks") and (code_only or case["expected_section_ids"]):
            continue
        context = rankings[case["id"]][strategy][:ANSWER_TOP_K]
        started = perf_counter()
        try:
            answer = answer_question(case["question"], context, base_url)
            citations = [
                {
                    "number": number,
                    "section_id": doc.metadata["section_id"],
                    "url": doc.metadata["source_url"],
                }
                for number, doc in cited_passages(answer, context)
            ]
            response = {
                "answer": answer,
                "citations": citations,
                "insufficient_evidence": answer == INSUFFICIENT_EVIDENCE and not citations,
            }
        except (ConnectionError, httpx.HTTPError, ResponseError, ChromaError, ValueError) as exc:
            response = {"error": str(exc)}
        row["generation"] = response | {
            "context_section_ids": [doc.metadata["section_id"] for doc in context],
            "seconds": round(perf_counter() - started, 2),
        }
        example = "~~~python\n" in response.get("answer", "")
        print(
            f"{row['id']}: {row['generation']['seconds']:.2f}s, "
            f"nguồn={len(response.get('citations', []))}, mã={example}",
            flush=True,
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--data-dir", type=Path, default=Path(os.getenv("DOCTUTOR_DATA_DIR", "data")))
    parser.add_argument("--ollama-url", default=os.getenv("OLLAMA_HOST") or DEFAULT_OLLAMA_URL)
    parser.add_argument("--answers", action="store_true", help="Ghi câu trả lời cho các ca code và ngoài phạm vi")
    parser.add_argument("--code-only", action="store_true", help="Chỉ sinh câu trả lời cho ca có kiểm thử Python")
    parser.add_argument("--strategy", choices=STRATEGIES, default=DEFAULT_STRATEGY)
    args = parser.parse_args()

    cases = load_cases(args.dataset)
    store = open_index(args.data_dir, args.ollama_url)
    rows, rankings = compare(cases, Retrieval(store))
    comparison = summarize(cases, rows)
    print(json.dumps(comparison, ensure_ascii=False, indent=2), flush=True)
    models = {
        model.model: model.digest
        for model in Client(host=args.ollama_url, timeout=15).list().models
        if model.model in (EMBEDDING_MODEL, CHAT_MODEL)
    }
    result = {
        "dataset": args.dataset.name,
        "dataset_sha256": sha256(args.dataset.read_bytes()).hexdigest(),
        "index": json.loads((args.data_dir / "index.json").read_text(encoding="utf-8")),
        "python": platform.python_version(),
        "packages": {name: version(name) for name in LIBRARIES},
        "models": models,
        "comparison": comparison,
        "cases": rows,
    }
    groups = sorted({case["group"] for case in cases if "group" in case})
    if groups:
        result["comparison_by_group"] = {
            group: summarize([case for case in cases if case.get("group") == group], rows)
            for group in groups
        }
    if args.answers:
        result["answer_strategy"] = args.strategy
        result["answer_top_k"] = ANSWER_TOP_K
        collect_answers(
            cases, rows, rankings, args.strategy, args.ollama_url, code_only=args.code_only
        )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
