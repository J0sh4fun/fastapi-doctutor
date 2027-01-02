"""Fetch pinned public documents, run local QA, and score reviewed answers."""

import argparse
import inspect
import json
import math
import re
import statistics
import unicodedata
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from urllib.request import Request, urlopen

import httpx
from ollama import Client

from fastapi_doctutor import document_readers, retrieval, uploads
from fastapi_doctutor.rag import CHAT_MODEL, EMBEDDING_MODEL, INSUFFICIENT_EVIDENCE
from fastapi_doctutor.runtime import ollama_urls
from fastapi_doctutor.uploads import UploadLibrary

FIXTURES = Path(__file__).with_name("real_documents")
REQUEST_AGENT = "FastAPI-DocTutor-Evaluation/0.5 (public source attribution benchmark)"
CELL_LABEL = re.compile(r"^([A-Z]{1,3}\d+) \([^\n]*?\):", re.MULTILINE)


def digest(data: bytes) -> str:
    return sha256(data).hexdigest()


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    staged = path.with_suffix(".tmp")
    staged.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    staged.replace(path)


def materialize(document: dict) -> bytes:
    request = Request(document["url"], headers={"User-Agent": REQUEST_AGENT})
    limit = document_readers.MAX_FILE_BYTES
    with urlopen(request, timeout=30) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"Source exceeds upload limit: {document['name']}")
    if selector := document["html_selector"]:
        from bs4 import BeautifulSoup

        root = BeautifulSoup(data, "html.parser").select_one(selector)
        if root is None:
            raise ValueError(f"Source article no longer found: {document['name']}")
        for element in reversed(root.select(
            "script, style, aside, nav, img, svg, figure, .navbox, .metadata, "
            ".mw-editsection, .noprint, .govuk-breadcrumbs"
        )):
            element.decompose()
        data = f'<!doctype html><html><meta charset="utf-8"><body>{root}</body></html>'.encode()
    return data


def fetch(corpus: Path, documents: list[dict]) -> None:
    corpus.mkdir(parents=True, exist_ok=True)
    for document in documents:
        path = corpus / document["name"]
        if path.is_file() and digest(path.read_bytes()) == document["sha256"]:
            continue
        data = materialize(document)
        if digest(data) != document["sha256"]:
            raise ValueError(f"Publisher returned a different revision for {path.name}. Use the pinned local copy.")
        path.write_bytes(data)
        print(f"Saved {path.name}", flush=True)


def load_split(split: str) -> tuple[list[dict], list[dict]]:
    manifest = read_json(FIXTURES / "manifest.json")["documents"]
    cases = [json.loads(line) for line in (FIXTURES / f"{split}.jsonl").read_text(encoding="utf-8").splitlines()]
    documents = [d for d in manifest if d["split"] == split]
    names = {d["name"] for d in documents}
    if any(source["name"] not in names for case in cases for claim in case["claims"] for source in claim["sources"]):
        raise ValueError("Case references a document outside its split.")
    if {d["family"] for d in documents} & {d["family"] for d in manifest if d["split"] != split}:
        raise ValueError("A document family occurs in both splits.")
    return documents, cases


def normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def supported(claim: dict, sources: list[dict]) -> bool:
    for expected in claim["sources"]:
        for source in sources:
            if (source["name"], source["location"]) != (expected["name"], expected["location"]):
                continue
            forms = [normalize(source["text"])]
            if source["name"].endswith(".xlsx"):
                # A cell address and value stay stable when the excerpt gains header labels.
                forms.append(normalize(CELL_LABEL.sub(r"\1:", source["text"])))
            if all(any(normalize(fragment) in form for form in forms) for fragment in expected["contains"]):
                return True
    return False


def _models(urls: tuple[str, str]) -> dict:
    models = {}
    for role, url, model in zip(("embedding", "generation"), urls, (EMBEDDING_MODEL, CHAT_MODEL), strict=True):
        endpoint = url if "://" in url else f"http://{url}"
        response = httpx.get(f"{endpoint.rstrip('/')}/api/version", timeout=15)
        response.raise_for_status()
        model_digest = next(item.digest for item in Client(host=url, timeout=15).list().models if item.model == model)
        models[role] = {"version": response.json()["version"], "model": model, "digest": model_digest}
    return models


def run(corpus: Path, split: str, output: Path, *, gpu_ingestion: bool = False) -> None:
    documents, cases = load_split(split)
    output.parent.mkdir(parents=True, exist_ok=True)
    urls = ollama_urls()
    ingestion_urls = (urls[1], urls[1]) if gpu_ingestion else urls
    measurement = {
        "split": split, "models": _models(urls),
        "implementation": {m.__name__: digest(Path(inspect.getfile(m)).read_bytes()) for m in (document_readers, uploads, retrieval)},
        "dataset_digest": digest((FIXTURES / f"{split}.jsonl").read_bytes()),
        "documents": {d["name"]: d["sha256"] for d in documents},
        "ingestion_uses_generation_endpoint": gpu_ingestion,
        "ingestion_seconds": {}, "rows": [],
    }
    with TemporaryDirectory(prefix="real-docs-", dir=output.parent.resolve(), ignore_cleanup_errors=True) as temp:
        library = UploadLibrary.ollama(Path(temp), *ingestion_urls)
        for document in documents:
            name = document["name"]
            contents = (corpus / name).read_bytes()
            if digest(contents) != document["sha256"]:
                raise ValueError(f"Wrong revision: {name}")
            start = perf_counter()
            library.add(name, contents)
            measurement["ingestion_seconds"][name] = round(perf_counter() - start, 3)
            print(f"{split}: indexed {name}", flush=True)
        if gpu_ingestion and urls != ingestion_urls:
            library = UploadLibrary.ollama(Path(temp), *urls)

        ranked = []
        generate = library.generate

        def capture(question, sources):
            ranked.extend(asdict(source) for source in sources)
            return generate(question, sources)

        library.generate = capture
        for index, case in enumerate(cases, 1):
            ranked.clear()
            start = perf_counter()
            answer, cited = library.ask(case["question"])
            measurement["rows"].append({
                "id": case["id"], "answer": answer,
                "ranked": list(ranked), "cited": [asdict(source) for source in cited],
                "seconds": round(perf_counter() - start, 3),
            })
            write_json(output, measurement)
            print(f"{split}: {index}/{len(cases)} {case['id']}", flush=True)


def score_case(case: dict, row: dict, review: dict | None) -> dict:
    claims = case["claims"]
    if not claims:
        return {"insufficient": row["answer"] == INSUFFICIENT_EVIDENCE and not row["cited"]}
    if review is None or review["answer_sha256"] != digest(row["answer"].encode()):
        raise ValueError(f"Review must match the exact answer for {case['id']}")
    flags = review["claims_correct"]
    if len(flags) != len(claims) or any(type(flag) is not bool for flag in flags):
        raise ValueError(f"Review must mark every claim for {case['id']}")
    hit = all(supported(claim, row["ranked"]) for claim in claims)
    grounded = [correct and supported(claim, row["cited"]) for claim, correct in zip(claims, flags, strict=True)]
    return {"hit_at_5": hit, "correct_with_source": all(grounded) and not review["unsupported_additions"],
            "grounded_claims": grounded}


def score(result_path: Path, review_path: Path) -> dict:
    result = read_json(result_path)
    documents, cases = load_split(result["split"])
    if result["dataset_digest"] != digest((FIXTURES / f"{result['split']}.jsonl").read_bytes()):
        raise ValueError("Result used a different revision of the question set.")
    if result["documents"] != {d["name"]: d["sha256"] for d in documents}:
        raise ValueError("Result used a different revision of the corpus.")
    reviews = read_json(review_path)
    per_case = {}
    for case, row in zip(cases, result["rows"], strict=True):
        if case["id"] != row["id"]:
            raise ValueError("Result case IDs do not match the question set.")
        per_case[case["id"]] = score_case(case, row, reviews.get(case["id"]))
    times = sorted(row["seconds"] for row in result["rows"])
    return {
        "summary": {metric: sum(row.get(metric, False) for row in per_case.values())
                    for metric in ("hit_at_5", "correct_with_source", "insufficient")},
        "seconds": {"p50": statistics.median(times), "p95": times[math.ceil(len(times) * .95) - 1]},
        "cases": per_case,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    download = sub.add_parser("fetch")
    download.add_argument("--corpus", type=Path, required=True)
    execute = sub.add_parser("run")
    execute.add_argument("--corpus", type=Path, required=True)
    execute.add_argument("--split", choices=("dev", "acceptance"), required=True)
    execute.add_argument("--output", type=Path, required=True)
    execute.add_argument("--gpu-ingestion", action="store_true", help="Build the index on the generation endpoint")
    grade = sub.add_parser("score")
    grade.add_argument("--result", type=Path, required=True)
    grade.add_argument("--review", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "fetch":
        fetch(args.corpus, read_json(FIXTURES / "manifest.json")["documents"])
    elif args.command == "run":
        run(args.corpus, args.split, args.output, gpu_ingestion=args.gpu_ingestion)
    else:
        print(json.dumps(score(args.result, args.review), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
