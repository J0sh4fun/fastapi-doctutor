"""Identify explicit implementation requests without altering the user's contract."""

import json
import re

CODE_REQUEST = re.compile(
    r"\b(?:ví\s+dụ\s+(?:python|code)|"
    r"(?:viết|tạo|cho|kèm|đưa)\s+(?:\w+\s+){0,3}"
    r"(?:code|mã\s+(?:python|nguồn)|(?:file|tệp|script|đoạn|ứng dụng)\s+(?:python|fastapi))|"
    r"(?:write|provide|generate)\s+(?:\w+\s+){0,3}(?:code|script|app))\b",
    re.IGNORECASE,
)
ROUTE = re.compile(r"\b(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\s+\x60?(/[\w/{}:.~-]*)")
ONLY_ID = re.compile(
    r"\b(?:chỉ\s+(?:tìm thấy|chấp nhận)|only\s+accepts?)\s+ID\s+(?:là\s+)?"
    r"[\x60\"']?([A-Za-z0-9_-]+)\b", re.IGNORECASE,
)
JSON_KEYS = re.compile(
    r"\bJSON\s+(?:chỉ\s+có|có\s+đúng)\s+(?:(?:đúng|một|hai|ba)\s+)*"
    r"(?:khóa\s+)?(?P<keys>[\x60]?[A-Za-z_]\w*[\x60]?"
    r"(?:\s*(?:,|và)\s*[\x60]?[A-Za-z_]\w*[\x60]?)*)",
    re.IGNORECASE,
)
SEARCH_BOILERPLATE = re.compile(
    r"\b(?:chạy độc lập|đầy đủ import(?: và app)?|có app|có đầy đủ import|"
    r"cho toàn bộ code|cho một ví dụ code đầy đủ|"
    r"viết (?:một )?(?:file|tệp|ứng dụng) (?:python )?fastapi(?: hoàn chỉnh)?)\b",
    re.IGNORECASE,
)


def requested_routes(question: str) -> list[tuple[str, str]]:
    return list(dict.fromkeys((method.lower(), path.rstrip(".:")) for method, path in ROUTE.findall(question)))


def requested_id(question: str) -> str | None:
    match = ONLY_ID.search(question)
    return match[1] if match else None


def example_requirements(question: str) -> str:
    lines = ["Nếu có căn cứ, trường code chứa toàn bộ mã Python."]
    routes = requested_routes(question)
    if routes:
        decorators = [f"@app.{method}({json.dumps(path, ensure_ascii=False)})" for method, path in routes]
        lines.append("Khai báo đủ các route với đường dẫn chính xác sau. " + ", ".join(decorators))
    if match := JSON_KEYS.search(question):
        keys = re.split(r"\s*(?:,|\s+và\s+)\s*", match["keys"])
        values = [key.strip("`") for key in keys]
        lines.append("JSON trả về chỉ có các khóa cấp cao " + json.dumps(values, ensure_ascii=False) + ".")
    if item_id := requested_id(question):
        lines.append("ID hợp lệ duy nhất do người hỏi đặt là chuỗi " + json.dumps(item_id) + ".")
    lines.append("Loại mọi tham số, khóa JSON và giá trị mẫu mà đề bài không yêu cầu.")
    return "\n".join(lines)


def asks_for_code(question: str) -> bool:
    return bool(
        CODE_REQUEST.search(question)
        or (ROUTE.search(question) and re.search(r"\b(?:viết|tạo|write)\b", question, re.I))
    )


def retrieval_query(question: str) -> str:
    if not asks_for_code(question):
        return question
    focused = " ".join(SEARCH_BOILERPLATE.sub(" ", question).split()).strip(" .,")
    return focused or question
