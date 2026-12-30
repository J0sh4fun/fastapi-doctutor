"""Run only generated code that was reviewed and pinned in the acceptance report."""

import ast
import json
import os
from hashlib import sha256
from pathlib import Path

import pytest
from fastapi import __version__ as fastapi_version
from fastapi.testclient import TestClient
from markdown_it import MarkdownIt

from fastapi_doctutor.corpus import FASTAPI_VERSION

ROOT = Path(__file__).resolve().parent
RESULTS = Path(os.getenv("DOCTUTOR_EVAL_RESULTS") or ROOT / "results.json")
RESULT_SET = json.loads(RESULTS.read_text(encoding="utf-8"))
REVIEW = (
    ROOT / "reviewed_examples.json"
    if RESULTS.resolve() == ROOT / "results.json"
    else RESULTS.with_suffix(".reviewed_examples.json")
)
CASES = [
    json.loads(line)
    for line in (ROOT / RESULT_SET["dataset"]).read_text(encoding="utf-8").splitlines()
]


@pytest.fixture(scope="module")
def evidence():
    review = json.loads(REVIEW.read_text(encoding="utf-8"))
    return {case["id"]: case for case in RESULT_SET["cases"]}, review


@pytest.mark.parametrize("case", [case for case in CASES if case.get("checks")], ids=lambda c: c["id"])
def test_reviewed_python_example(case, evidence):
    assert fastapi_version == FASTAPI_VERSION
    results, review = evidence
    result = results[case["id"]].get("generation", {})
    assert "answer" in result, f"{case['id']} did not produce an answer: {result.get('error', 'no result recorded')}"
    examples = [
        token.content
        for token in MarkdownIt("commonmark").parse(result["answer"])
        if token.type == "fence" and token.info.strip() == "python"
    ]
    assert examples, f"{case['id']} produced no verified Python example"
    reviewed = review[case["id"]]
    code = examples[0]
    assert sha256(code.encode("utf-8")).hexdigest() == reviewed["code_sha256"], (
        "Generated code must be reviewed again before running it."
    )
    namespace = {"__name__": "reviewed_example"}
    exec(compile(code, f"<{case['id']}>", "exec"), namespace)
    if test_function := case.get("requirements", {}).get("test_function"):
        assert callable(namespace.get(test_function)), f"Missing {test_function}"
        namespace[test_function]()
    if alias := case.get("requirements", {}).get("alias"):
        assert alias in namespace
        alias_routes = {
            (decorator.func.attr, decorator.args[0].value)
            for function in ast.parse(code).body
            if isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef))
            if any(
                isinstance(arg.annotation, ast.Name) and arg.annotation.id == alias
                for arg in (*function.args.posonlyargs, *function.args.args, *function.args.kwonlyargs)
            )
            for decorator in function.decorator_list
            if isinstance(decorator, ast.Call) and isinstance(decorator.func, ast.Attribute)
            and decorator.args and isinstance(decorator.args[0], ast.Constant)
        }
        for check in case["checks"]:
            assert (check.get("method", "GET").lower(), check["path"].split("?", 1)[0]) in alias_routes
    with TestClient(namespace["app"], follow_redirects=False) as client:
        for check in case["checks"]:
            uploaded = {
                field: (item["filename"], item["content"].encode("utf-8"), item["content_type"])
                for field, item in check.get("request_files", {}).items()
            }
            response = client.request(
                check.get("method", "GET"), check["path"],
                params=check.get("params"), json=check.get("request_json"),
                headers=check.get("request_headers"), files=uploaded or None,
            )
            assert response.status_code == check["status"]
            if "json" in check:
                assert response.json() == check["json"]
            for header, value in check.get("headers", {}).items():
                assert response.headers[header] == value
