"""Measure the Gradio beta from two independent client sessions."""

import argparse
from contextlib import ExitStack
from math import ceil
from pathlib import Path
from time import perf_counter, sleep

import httpx
from gradio_client import Client
from gradio_client.utils import Status

from evaluation.benchmark import load_cases, write_result
from fastapi_doctutor.rag import INSUFFICIENT_EVIDENCE
from fastapi_doctutor.runtime import AI_TIMEOUT, AI_UNAVAILABLE, CORPUS_UNAVAILABLE


def p95(values: list[float]) -> float | None:
    return sorted(values)[ceil(0.95 * len(values)) - 1] if values else None


def lookup(client: httpx.Client) -> dict:
    started = perf_counter()
    try:
        response = client.post("/gradio_api/run/lookup", json={"data": ["Dùng TestClient thế nào?", "testing"]})
        response.raise_for_status()
        has_source = "/blob/0.128.0/" in response.json()["data"][0]
    except (httpx.HTTPError, ValueError, KeyError, IndexError) as exc:
        return {"seconds": round(perf_counter() - started, 3), "has_source": False, "error": type(exc).__name__}
    return {
        "seconds": round(perf_counter() - started, 3),
        "has_source": has_source,
    }


def run_pair(clients: list[Client], cases: list[dict], http: httpx.Client) -> tuple[list[dict], dict]:
    jobs = []
    pair_started = perf_counter()
    for client, case in zip(clients, cases, strict=True):
        submitted = perf_counter()
        job = client.submit(case["question"], "all", api_name="/ask")
        jobs.append((job, {"id": case["id"], "expects_code": bool(case.get("checks"))}, submitted))

    rows = []
    lookup_result = None
    while jobs:
        pending = []
        for job, row, started in jobs:
            elapsed = perf_counter() - started
            status = job.status().code
            if status in (Status.PROCESSING, Status.ITERATING, Status.PROGRESS) and "queue_seconds" not in row:
                row["queue_seconds"] = round(elapsed, 3)
            if not job.done() and elapsed < 210:
                pending.append((job, row, started))
                continue
            row["seconds"] = round(elapsed, 3)
            if "queue_seconds" in row:
                row["processing_seconds"] = round(elapsed - row["queue_seconds"], 3)
            try:
                explanation, code, citations = job.result(timeout=0)
                row["has_code"] = bool(code)
                row["has_source"] = "/blob/0.128.0/" in citations
                if explanation == AI_TIMEOUT:
                    row["status"] = "ai_timeout"
                elif explanation in (AI_UNAVAILABLE, CORPUS_UNAVAILABLE, INSUFFICIENT_EVIDENCE):
                    row["status"] = "fallback"
                elif row["expects_code"] and not row["has_code"]:
                    row["status"] = "missing_code"
                else:
                    row["status"] = "answer" if row["has_source"] else "missing_source"
            except Exception as exc:
                job.cancel()
                row["status"] = type(exc).__name__
            rows.append(row)
        jobs = pending
        if lookup_result is None and (
            any("queue_seconds" in row for _, row, _ in jobs) or perf_counter() - pair_started >= 0.25 or not jobs
        ):
            lookup_result = lookup(http)
            lookup_result["while_ai_pending"] = bool(jobs)
        if jobs:
            sleep(0.08)
    return rows, lookup_result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--rounds", type=int, default=10)
    parser.add_argument("--cases", type=Path, default=Path(__file__).with_name("dev_v03.jsonl"))
    args = parser.parse_args()
    if args.rounds < 1:
        parser.error("--rounds phải lớn hơn 0.")
    cases = load_cases(args.cases)
    explanations = [case for case in cases if not case.get("checks")]
    examples = [case for case in cases if case.get("checks")]
    ordered = []
    for explanation, example in zip(explanations, examples):
        ordered.extend((explanation, example))
    ordered.extend(explanations[len(examples):])
    ordered.extend(examples[len(explanations):])
    pairs = [ordered[index:index + 2] for index in range(0, len(ordered), 2)]
    if len(ordered) < 2 or any(len(pair) != 2 for pair in pairs):
        parser.error("Bộ câu hỏi cần đủ hai ca cho mỗi cặp phiên.")
    with ExitStack() as stack:
        http = stack.enter_context(httpx.Client(base_url=args.url, timeout=10))
        config = http.get("/config")
        config.raise_for_status()
        endpoints = {dep["api_name"] for dep in config.json()["dependencies"]}
        if endpoints & {"evaluate", "rank_batch"}:
            parser.error("Tắt endpoint nghiệm thu trước khi chạy bài thử Funnel.")
        clients = [Client(args.url, verbose=False, analytics_enabled=False) for _ in range(2)]
        for client in clients:
            stack.callback(client.close)
        warmup, _ = run_pair(clients[:1], cases[:1], http)
        result = {"url": args.url, "sessions": len(clients), "warmup": warmup[0], "lookups": [], "requests": []}
        for index in range(args.rounds):
            pair = pairs[index % len(pairs)]
            requests, found = run_pair(clients, pair, http)
            result["requests"].extend(requests)
            result["lookups"].append(found)
            answered = [row for row in result["requests"] if row["status"] == "answer"]
            result["summary"] = {
                "answers": len(answered),
                "total": len(result["requests"]),
                "timeouts": sum(row["status"] in ("ai_timeout", "TimeoutError") for row in result["requests"]),
                "lookups_with_sources": sum(row["has_source"] for row in result["lookups"]),
                "lookup_p95_seconds": p95([row["seconds"] for row in result["lookups"] if row["has_source"]]),
                "answer_p95_seconds": p95([row["seconds"] for row in answered]),
                "queue_observations": sum("queue_seconds" in row for row in answered),
                "queue_p95_seconds": p95([row["queue_seconds"] for row in answered if "queue_seconds" in row]),
                "processing_p95_seconds": p95([row["processing_seconds"] for row in answered if "processing_seconds" in row]),
            }
            write_result(args.output, result)
            print(result["summary"], flush=True)


if __name__ == "__main__":
    main()
