"""Exercise the private Space with two concurrent requests and independent CPU lookup."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from time import perf_counter

from gradio_client import Client
from huggingface_hub import HfApi, get_token

CASES = ("d01", "d11")
ROOT = Path(__file__).resolve().parents[2]


def ask(client: Client, case_id: str) -> dict:
    started = perf_counter()
    answer, code, sources, metrics = client.submit(case_id, False, api_name="/ask").result(timeout=120)
    return {
        "case": case_id,
        "caller_seconds": round(perf_counter() - started, 3),
        "answer": answer,
        "code": code,
        "sources": sources,
        "metrics": metrics,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("space", help="Private Hugging Face Space ID")
    args = parser.parse_args()
    api = HfApi()
    space = api.space_info(args.space, token=True)
    runtime = api.get_space_runtime(repo_id=args.space, token=True)
    if not space.private or runtime.hardware != "zero-a10g" or runtime.stage != "RUNNING":
        parser.error("The probe must target a running private ZeroGPU Space.")

    token = get_token()
    with (
        closing(Client(args.space, token=token, verbose=False, analytics_enabled=False)) as first,
        closing(Client(args.space, token=token, verbose=False, analytics_enabled=False)) as second,
        ThreadPoolExecutor(max_workers=2) as pool,
    ):
        if first.session_hash == second.session_hash:
            raise RuntimeError("The probe needs two separate Gradio sessions.")
        requests = [pool.submit(ask, client, case_id) for client, case_id in zip((first, second), CASES, strict=True)]
        started = perf_counter()
        excerpts, links, lookup = first.submit(CASES[0], api_name="/lookup").result(timeout=30)
        result = {
            "space_commit": space.sha,
            "cpu_lookup": {**lookup, "caller_seconds": round(perf_counter() - started, 3), "has_sources": bool(links)},
            "answers": [request.result() for request in requests],
        }
        _, _, _, fallback = second.submit(CASES[1], True, api_name="/ask").result(timeout=30)
        _, fallback_links, fallback_lookup = second.submit(CASES[1], api_name="/lookup").result(timeout=30)
        result["simulated_failure"] = {
            "ai_status": fallback["status"],
            "has_sources": bool(fallback_links),
            "section_ids": fallback_lookup["section_ids"],
        }

    path = ROOT / "data" / "zerogpu-smoke-result.json"
    path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {path}")
    if not (
        excerpts and links and fallback_links and fallback["status"] == "fallback"
        and all(row["metrics"]["status"] == "ok" and row["metrics"].get("expected_source_cited") for row in result["answers"])
        and result["answers"][1]["code"]
    ):
        raise SystemExit("ZeroGPU smoke did not meet its source, code, or fallback checks.")


if __name__ == "__main__":
    main()
