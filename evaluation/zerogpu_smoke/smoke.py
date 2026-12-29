"""CPU lookup and validation for the ZeroGPU probe."""

import json
import re
from pathlib import Path

from rank_bm25 import BM25Okapi

from fastapi_doctutor.code_validation import example_problem, restore_encoded_newlines
from fastapi_doctutor.question import asks_for_code, requested_query_default, retrieval_query

WORD = re.compile(r"\w+")
FENCED_JSON = re.compile(r"```(?:json)?\s*\n(.*?)\n\s*```", re.IGNORECASE | re.DOTALL)


class SmokeCorpus:
    def __init__(self, path: Path):
        data = json.loads(path.read_text(encoding="utf-8"))
        self.cases = {case["id"]: case for case in data["cases"]}
        self.passages = data["passages"]
        self.index = BM25Okapi([WORD.findall(row["text"].casefold()) for row in self.passages])

    def search(self, case_id: str, limit: int = 6) -> list[dict]:
        question = self.cases[case_id]["question"]
        terms = WORD.findall(retrieval_query(question).casefold())
        if requested_query_default(question):
            terms.extend(("query", "parameters", "default", "defaults"))
        scores = self.index.get_scores(terms)
        ranked = sorted(range(len(scores)), key=scores.__getitem__, reverse=True)
        return [self.passages[i] for i in ranked[:limit] if scores[i] > 0]


def source_links(passages: list[dict]) -> str:
    return "\n\n".join(f"[{row['title']}]({row['source_url']})" for row in passages)


def validate_answer(raw: str, question: str, passages: list[dict]) -> tuple[str, str, list[dict]]:
    text = raw.strip()
    if fenced := FENCED_JSON.fullmatch(text):
        text = fenced[1]
    try:
        answer = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError("Đáp án chưa đúng định dạng JSON.") from exc
    if not isinstance(answer, dict):
        raise ValueError("Đáp án phải là một đối tượng JSON.")
    explanation, code, citations = (answer.get(key) for key in ("answer", "code", "citations"))
    if not isinstance(explanation, str) or not explanation.strip():
        raise ValueError("Thiếu phần giải thích.")
    if not isinstance(citations, list) or not citations or any(
        type(number) is not int or not 1 <= number <= len(passages) for number in citations
    ):
        raise ValueError("Thiếu nguồn hoặc số trích dẫn nằm ngoài tài liệu.")
    if not isinstance(code, str) or (asks_for_code(question) and not code.strip()):
        raise ValueError("Thiếu mã Python mà câu hỏi yêu cầu.")
    code = restore_encoded_newlines(code.strip())
    if code and (problem := example_problem(code, question)):
        raise ValueError(problem)
    return explanation, code, [passages[number - 1] for number in dict.fromkeys(citations)]
