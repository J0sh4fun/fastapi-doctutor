"""Compare retrievers on fixed questions and optionally record local model output."""

import argparse
import json
import os
import platform
from collections.abc import Callable
from contextlib import ExitStack
from functools import lru_cache
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter

import httpx
from chromadb.errors import ChromaError
from ollama import Client, ResponseError

from fastapi_doctutor.corpus import CORE_TOPICS
from fastapi_doctutor.portable import PortableStore, read_corpus, read_vectors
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
from fastapi_doctutor.runtime import DocTutor, ollama_urls
from fastapi_doctutor.transformers_backend import CHAT_REPO, CHAT_REVISION, QwenEncoder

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


def compare(cases: list[dict], rank: Callable[[str], dict]) -> tuple[list[dict], dict]:
    rows = []
    context = {}
    for case in cases:
        question = case["question"]
        started = perf_counter()
        rankings = rank(question)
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


def compare_space(cases: list[dict], client, profiles: list[str], documents: list) -> dict:
    by_id = {doc.metadata["section_id"]: doc for doc in documents}
    output = {profile: ([], {}) for profile in profiles}
    for start in range(0, len(cases), 16):
        batch = cases[start:start + 16]
        began = perf_counter()
        result = client.submit([case["question"] for case in batch], profiles, api_name="/rank_batch").result(timeout=145)
        print(f"Xếp hạng {start + 1}–{start + len(batch)}: {perf_counter() - began:.2f}s", flush=True)
        for profile in profiles:
            rows, context = output[profile]
            for case, ranking in zip(batch, result[profile], strict=True):
                context[case["id"]] = {method: [by_id[key] for key in ids] for method, ids in ranking.items()}
                rows.append({
                    "id": case["id"], "question": case["question"],
                    "retrieval": {
                        method: {"section_ids": ids, "first_hit": first_hit(ids, case["expected_section_ids"])}
                        for method, ids in ranking.items()
                    },
                })
    return output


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
    *, code_only: bool, space=None, tutor: DocTutor | None = None, profile: str = "beta",
    on_update: Callable[[], None] | None = None,
) -> str:
    for case, row in zip(cases, rows, strict=True):
        if not case.get("checks") and (code_only or case["expected_section_ids"]):
            continue
        if row.get("generation") and "error" not in row["generation"]:
            continue
        context = rankings[case["id"]][strategy][:ANSWER_TOP_K]
        started = perf_counter()
        if space is not None:
            try:
                remote = space.submit(case["question"], profile, strategy, api_name="/evaluate").result(timeout=145)
                response = remote["generation"] | {"caller_seconds": round(perf_counter() - started, 2)}
            except Exception as exc:
                response = {"error": f"{type(exc).__name__}: {exc}"}
                if "exceeded your free zerogpu quota" in str(exc).casefold():
                    response["failure_kind"] = "quota"
        elif tutor is not None:
            try:
                response = tutor.generate(case["question"], context)
            except (TimeoutError, ConnectionError, httpx.HTTPError, ResponseError, ChromaError, ValueError) as exc:
                response = {"error": str(exc), "failure_kind": type(exc).__name__}
        else:
            try:
                answer = answer_question(case["question"], context, base_url)
                citations = [
                    {"number": number, "section_id": doc.metadata["section_id"], "url": doc.metadata["source_url"]}
                    for number, doc in cited_passages(answer, context)
                ]
                response = {
                    "answer": answer,
                    "citations": citations,
                    "insufficient_evidence": answer == INSUFFICIENT_EVIDENCE and not citations,
                }
            except (ConnectionError, httpx.HTTPError, ResponseError, ChromaError, ValueError) as exc:
                response = {"error": str(exc)}
        row["generation"] = {
            "context_section_ids": [doc.metadata["section_id"] for doc in context],
            "seconds": round(perf_counter() - started, 2),
        } | response
        example = "~~~python\n" in response.get("answer", "")
        print(
            f"{row['id']}: {row['generation']['seconds']:.2f}s, "
            f"nguồn={len(response.get('citations', []))}, mã={example}",
            flush=True,
        )
        if on_update:
            on_update()
        if response.get("failure_kind") == "quota":
            return "quota"
    return "completed"


def write_result(path: Path, result: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False) as pending:
        temp = Path(pending.name)
        try:
            json.dump(result, pending, ensure_ascii=False, indent=2)
            pending.write("\n")
            pending.close()
            temp.replace(path)
        finally:
            pending.close()
            temp.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--data-dir", type=Path, default=Path(os.getenv("DOCTUTOR_DATA_DIR", "data")))
    parser.add_argument("--ollama-url", default=os.getenv("OLLAMA_HOST") or DEFAULT_OLLAMA_URL,
                        help="Địa chỉ mặc định cho cả hai vai trò Ollama")
    parser.add_argument("--answers", action="store_true", help="Ghi câu trả lời cho các ca code và ngoài phạm vi")
    parser.add_argument("--code-only", action="store_true", help="Chỉ sinh câu trả lời cho ca có kiểm thử Python")
    parser.add_argument("--strategy", choices=STRATEGIES, default=DEFAULT_STRATEGY)
    parser.add_argument("--portable-dir", type=Path, help="Dùng kho vector Transformers thay cho Chroma/Ollama")
    parser.add_argument("--cache-dir", type=Path, help="Thư mục cache cho encoder Transformers")
    parser.add_argument("--offline", action="store_true", help="Chỉ đọc checkpoint đã có trên máy")
    parser.add_argument("--profile", choices=("core", "beta"), default="beta")
    parser.add_argument("--compare-core", action="store_true", help="Đo thêm kho 6 chủ đề trong cùng lượt chạy")
    parser.add_argument("--space", help="Space Gradio riêng tư đã bật DOCTUTOR_ENABLE_EVALUATION")
    parser.add_argument("--app-backend", choices=("ollama", "transformers"), help="Chạy cùng backend với Gradio local")
    parser.add_argument("--resume", action="store_true", help="Tiếp tục kết quả đã lưu cho cùng revision Space")
    args = parser.parse_args()
    if args.app_backend and args.space:
        parser.error("Chọn một trong --app-backend và --space.")
    if args.portable_dir and args.answers and not (args.space or args.app_backend):
        parser.error("Sinh câu trả lời qua Gradio cần --space hoặc --app-backend.")
    if not args.portable_dir and (args.profile != "beta" or args.compare_core or args.space or args.app_backend):
        parser.error("Cấu hình này cần --portable-dir.")
    if args.resume and (not args.space or not args.answers):
        parser.error("--resume cần --space và --answers.")

    with ExitStack() as stack:
        client = None
        commit = None
        if args.space:
            from gradio_client import Client as SpaceClient
            from huggingface_hub import HfApi, get_token

            info = HfApi().space_info(args.space, token=True)
            if not info.private:
                parser.error("Chỉ chạy nghiệm thu trên Space riêng tư.")
            commit = info.sha
            client = SpaceClient(args.space, token=get_token(), verbose=False, analytics_enabled=False)
            stack.callback(client.close)
        benchmark(args, client, commit)


def benchmark(args, client, commit: str | None) -> None:
    cases = load_cases(args.dataset)
    tutor = None
    endpoints = None
    if args.app_backend:
        tutor = DocTutor(args.portable_dir)
        if args.app_backend == "ollama":
            embedding_url, generation_url = ollama_urls(args.ollama_url)
            tutor.load_ollama(args.data_dir, embedding_url, generation_url)
            manifest, models = ollama_configuration(args.data_dir, embedding_url, generation_url)
            endpoints = {"embedding": embedding_url, "generation": generation_url}
            manifest["corpus_sha256"] = sha256((args.portable_dir / "corpus.json").read_bytes()).hexdigest()
        else:
            tutor.load_models("cpu", cache_dir=args.cache_dir, offline=args.offline)
            manifest = tutor.manifest
            models = {manifest["embedding_model"]: manifest["embedding_revision"], CHAT_REPO: CHAT_REVISION}
    elif args.portable_dir:
        documents, digest = read_corpus(args.portable_dir)
        vectors, manifest = read_vectors(args.portable_dir, documents, digest)
        if client is None:
            encoder = QwenEncoder("cpu", cache_dir=args.cache_dir, offline=args.offline)
            embed_query = lru_cache(maxsize=128)(encoder.query)
            store = PortableStore(
                documents, vectors=vectors, embed_query=embed_query, topics=CORE_TOPICS if args.profile == "core" else None,
            )
        models = {manifest["embedding_model"]: manifest["embedding_revision"], CHAT_REPO: CHAT_REVISION}
    else:
        store = open_index(args.data_dir, args.ollama_url)
        manifest, models = ollama_configuration(args.data_dir, args.ollama_url)
    if args.resume:
        result = json.loads(args.output.read_text(encoding="utf-8"))
        expected = {
            "dataset_sha256": sha256(args.dataset.read_bytes()).hexdigest(), "space_commit": commit,
            "index": manifest, "profile": args.profile, "answer_strategy": args.strategy,
            "code_only": args.code_only,
        }
        if any(result.get(key) != value for key, value in expected.items()):
            raise ValueError("Kết quả cũ không khớp revision Space, dữ liệu hoặc cấu hình nghiệm thu.")
        by_id = {doc.metadata["section_id"]: doc for doc in documents}
        rows = result["cases"]
        rankings = {
            row["id"]: {
                method: [by_id[key] for key in found["section_ids"]]
                for method, found in row["retrieval"].items()
            } for row in rows
        }
        record_generation(args, cases, rows, rankings, client, result)
        return
    if tutor is not None:
        rows, rankings = compare(cases, lambda question: tutor.retrieve(
            question, "all", strategy="compare", core=args.profile == "core",
        ))
    elif client is None:
        retrieval = Retrieval(store)
        rows, rankings = compare(cases, lambda question: retrieval.compare(question, TOP_K))
    else:
        profiles = list(dict.fromkeys((args.profile, "core"))) if args.compare_core else [args.profile]
        remote = compare_space(cases, client, profiles, documents)
        rows, rankings = remote[args.profile]
    comparison = summarize(cases, rows)
    print(json.dumps(comparison, ensure_ascii=False, indent=2), flush=True)
    result = {
        "dataset": args.dataset.name,
        "dataset_sha256": sha256(args.dataset.read_bytes()).hexdigest(),
        "index": manifest,
        "profile": args.profile,
        "python": platform.python_version(),
        "packages": {name: version(name) for name in LIBRARIES},
        "models": models,
        "comparison": comparison,
        "cases": rows,
    }
    if commit:
        result["space_commit"] = commit
    if args.app_backend:
        result["app_backend"] = args.app_backend
    if endpoints:
        servers = {}
        for url in set(endpoints.values()):
            server_url = url if "://" in url else f"http://{url}"
            response = httpx.get(f"{server_url.rstrip('/')}/api/version", timeout=15)
            response.raise_for_status()
            servers[url] = response.json()["version"]
        result["ollama_endpoints"] = {
            role: {"url": url, "version": servers[url]} for role, url in endpoints.items()
        }
    if args.compare_core:
        if tutor is not None:
            core_rows, _ = compare(cases, lambda question: tutor.retrieve(question, "all", strategy="compare", core=True))
        elif client is None:
            core_store = PortableStore(documents, vectors=vectors, embed_query=embed_query, topics=CORE_TOPICS)
            core_retrieval = Retrieval(core_store)
            core_rows, _ = compare(cases, lambda question: core_retrieval.compare(question, TOP_K))
        else:
            core_rows, _ = remote["core"]
        result["six_topic_comparison"] = summarize(cases, core_rows)
    groups = sorted({case["group"] for case in cases if "group" in case})
    if groups:
        result["comparison_by_group"] = {
            group: summarize([case for case in cases if case.get("group") == group], rows)
            for group in groups
        }
    if args.answers:
        record_generation(args, cases, rows, rankings, client, result, tutor=tutor)
    else:
        write_result(args.output, result)


def ollama_configuration(data_dir: Path, base_url: str, generation_url: str | None = None) -> tuple[dict, dict]:
    manifest = json.loads((data_dir / "index.json").read_text(encoding="utf-8"))
    models = {}
    roles = {base_url: {EMBEDDING_MODEL, CHAT_MODEL}}
    if generation_url and generation_url != base_url:
        roles = {base_url: {EMBEDDING_MODEL}, generation_url: {CHAT_MODEL}}
    for url, expected in roles.items():
        models.update(
            (model.model, model.digest)
            for model in Client(host=url, timeout=15).list().models if model.model in expected
        )
    return manifest, models


def record_generation(args, cases, rows, rankings, client, result, *, tutor: DocTutor | None = None) -> None:
    result.update(answer_strategy=args.strategy, answer_top_k=ANSWER_TOP_K, code_only=args.code_only)
    result["generation_status"] = "running"
    write_result(args.output, result)
    result["generation_status"] = collect_answers(
        cases, rows, rankings, args.strategy, args.ollama_url,
        code_only=args.code_only, space=client, tutor=tutor, profile=args.profile,
        on_update=lambda: write_result(args.output, result),
    )
    write_result(args.output, result)
    if result["generation_status"] == "quota":
        print(f"ZeroGPU đã từ chối do quota. Đã lưu {args.output} để chạy tiếp với --resume.", flush=True)


if __name__ == "__main__":
    main()
