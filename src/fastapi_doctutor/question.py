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
ROUTE_KIND = re.compile(
    r"\b(?:route|endpoint|path operation)\s+\x60?(?P<kind>không đồng bộ|đồng bộ|async(?: def)?|sync)\b"
    r"|\b(?P<english>asynchronous|synchronous|async|sync)\s+(?:route|endpoint|path operation)\b",
    re.IGNORECASE,
)
ROUTE_KIND_CHOICE = re.compile(
    r"\b(?:hay|hoặc|or|và|and|vs\.?)\s+\x60?(?:không đồng bộ|đồng bộ|async|sync|asynchronous|synchronous)\b"
    r"|\b(?:so sánh|phân biệt|compare|difference)\b",
    re.IGNORECASE,
)
ROUTE_KIND_NEGATION = re.compile(
    r"\b(?:không (?:dùng|cần)|tránh|avoid|instead of)\s+(?:(?:một|a|an)\s+)?$", re.IGNORECASE,
)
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
ALIAS_NAME = re.compile(r"(?i:\balias\s+(?:(?:tên|là)\s+)?)(?:\x60([A-Za-z_]\w*)\x60|([A-Z]\w*))")
QUERY_DEFAULT = re.compile(
    r"\bquery(?:\s+parameter)?\s+[\x60]?([a-z_]\w*)[\x60]?\s+kiểu\s+"
    r"(int|float|bool|str)\s*,?\s+mặc định\s+(None|True|False|-?\d+(?:\.\d+)?)\b"
)
STANDALONE_EXAMPLE = re.compile(r"\b(?:file|tệp|script)\s+Python\b|\bchạy\s+độc\s+lập\b", re.IGNORECASE)
TEST_FUNCTION = re.compile(r"\b(test_[a-zA-Z_]\w*)\b")
UPLOAD_FIELD = re.compile(r"\b(?:trường(?:\s+tên)?|field(?:\s+named)?)\s+[\x60]?([A-Za-z_][A-Za-z0-9_]*)\b", re.IGNORECASE)
RESPONSE_MODEL_OPTION = re.compile(
    r"\b(không\s+)?(?:dùng|sử dụng|khai báo|truyền|đặt|bật)\s+[\x60]?"
    r"(response_model_exclude_unset|response_model)\b(?:\s*=\s*(None|True|False)\b)?",
    re.IGNORECASE,
)
SEARCH_BOILERPLATE = re.compile(
    r"\b(?:chạy độc lập|đầy đủ import(?: và app)?|có app|có đầy đủ import|"
    r"cho toàn bộ code|cho một ví dụ code đầy đủ|"
    r"viết (?:một )?(?:file|tệp|ứng dụng) (?:python )?fastapi(?: hoàn chỉnh)?)\b",
    re.IGNORECASE,
)
SEARCH_TERMS = (
    (r"\b(?:testclient|pytest|kiểm\s+thử)\b", "testing using TestClient pytest"),
    (r"\b(?:apirouter|include_router|router\s+con|router\s+cha)\b", "bigger applications APIRouter include router"),
    (r"\b(?:cors|corsmiddleware|preflight)\b", "CORS CORSMiddleware cross origin"),
    (r"\b(?:uploadfile|multipart|tải\s+tệp|tệp\s+tải)\b", "request files UploadFile form data"),
    (r"\b(?:thứ tự\s+(?:route|đường dẫn)|route\s+cố định|order\s+matters)\b",
     "path parameters order matters fixed path before dynamic path"),
    (r"\b(?:request\s+body|json\s+body|body\s+json|dữ liệu\s+yêu cầu)\b",
     "request body declare model as a parameter Pydantic"),
    (r"\b(?:tham số\s+đường dẫn|path\s+parameters?)\b", "path parameters"),
    (r"(?:đường dẫn|path parameter).*(?:lỗi|không hợp lệ|không chuyển|gõ chữ)",
     "path parameters data validation parsing error"),
    (r"\b(?:lọc\s+trường|response_model\b.*(?:chỉ có|bỏ trường))", "response model data filtering"),
    (r"\b(?:ưu tiên|hiệu lực|precedence)\b.*\bresponse_model\b|"
     r"\bresponse_model\b.*\b(?:ưu tiên|hiệu lực|precedence)\b", "response model priority return type"),
    (r"\b(?:headers?|retry-after)\b.*\b(?:http|lỗi|httpexception)\b|"
     r"\b(?:http|lỗi|httpexception)\b.*\b(?:headers?|retry-after)\b", "add custom headers"),
)


def requested_routes(question: str) -> list[tuple[str, str]]:
    return list(dict.fromkeys((method.lower(), path.rstrip(".:")) for method, path in ROUTE.findall(question)))


def requested_route_definition(question: str) -> str | None:
    if ROUTE_KIND_CHOICE.search(question):
        return None
    definitions = {
        "def" if (match["kind"] or match["english"]).lower() in {"đồng bộ", "sync", "synchronous"}
        else "async def"
        for match in ROUTE_KIND.finditer(question)
        if not ROUTE_KIND_NEGATION.search(question[:match.start()])
    }
    return definitions.pop() if len(definitions) == 1 else None


def requested_id(question: str) -> str | None:
    match = ONLY_ID.search(question)
    return match[1] if match else None


def requested_alias(question: str) -> str | None:
    match = ALIAS_NAME.search(question) if re.search(r"\b(?:Depends|dependency)\b", question, re.I) else None
    return (match[1] or match[2]) if match else None


def requested_query_default(question: str) -> tuple[str, str, str] | None:
    match = QUERY_DEFAULT.search(question)
    return (match[1], match[2], match[3]) if match else None


def requested_upload_field(question: str) -> str | None:
    if re.search(r"\b(?:UploadFile|multipart)\b", question, re.IGNORECASE):
        match = UPLOAD_FIELD.search(question)
        return match[1] if match else None
    return None


def requested_response_options(question: str) -> dict[str, str | None]:
    return {
        name.lower(): value.title() if value else ("True" if name.lower().endswith("_unset") else None)
        for negation, name, value in RESPONSE_MODEL_OPTION.findall(question)
        if not negation
    }


def requires_request_body(question: str) -> bool:
    explicitly_optional = re.search(
        r"\b(?:request )?body\s+(?:là\s+)?(?:không bắt buộc|tùy chọn|tuỳ chọn|có thể bỏ trống)\b",
        question, re.I,
    )
    return not explicitly_optional and bool(re.search(r"\brequest body\b.*\bbắt buộc\b", question, re.I))


def example_requirements(question: str) -> str:
    lines = ["Nếu có căn cứ, trường code chứa toàn bộ mã Python."]
    routes = requested_routes(question)
    if routes:
        owner = "router" if re.search(r"\bAPIRouter\b", question) else "app"
        decorators = [f"@{owner}.{method}({json.dumps(path, ensure_ascii=False)})" for method, path in routes]
        lines.append("Khai báo đủ các route với đường dẫn chính xác sau. " + ", ".join(decorators))
    if STANDALONE_EXAMPLE.search(question):
        lines.append("Ví dụ chạy độc lập phải khai báo biến app = FastAPI() và đủ import.")
    if definition := requested_route_definition(question):
        lines.append(f"Khai báo hàm xử lý route được yêu cầu bằng `{definition}`.")
    if re.search(r"\bHTTPException\b", question):
        lines.append("Dùng raise HTTPException và giữ status_code, detail, headers của đề bài. Giá trị header là chuỗi.")
    if "include_router" in question:
        lines.append("Gắn APIRouter vào app bằng app.include_router với prefix được yêu cầu.")
    if test := TEST_FUNCTION.search(question):
        lines.append(f"Khai báo hàm {test[1]}, gọi TestClient và kiểm tra phản hồi bằng assert.")
    if field := requested_upload_field(question):
        lines.append(f"Giữ đúng tên trường multipart {field} trong chữ ký hàm hoặc đặt File(alias={json.dumps(field)}).")
    if re.search(r"\bUploadFile\b", question, re.I):
        lines.append(
            "Nếu cần đọc tệp trong route async, dùng await upload.read(), với upload là tham số UploadFile. "
            "upload.file là tệp đồng bộ."
        )
    if match := JSON_KEYS.search(question):
        keys = re.split(r"\s*(?:,|\s+và\s+)\s*", match["keys"])
        values = [key.strip("`") for key in keys]
        lines.append("JSON trả về chỉ có các khóa cấp cao " + json.dumps(values, ensure_ascii=False) + ".")
    if item_id := requested_id(question):
        lines.append("ID hợp lệ duy nhất do người hỏi đặt là chuỗi " + json.dumps(item_id) + ".")
    alias = requested_alias(question)
    if alias:
        lines.append(
            f"Gán {alias} = Annotated[kiểu_trả_về, Depends(hàm_dependency)]. "
            f"Mỗi hàm route dùng một tham số có kiểu {alias}. Khai báo giá trị mặc định "
            "trong hàm dependency và trả về giá trị nhận được từ dependency."
        )
    if default_query := requested_query_default(question):
        name, annotation, default = default_query
        owner = "dependency" if alias else "route"
        lines.append(f"Trong chữ ký hàm {owner}, khai báo query parameter chính xác là {name}: {annotation} = {default}.")
    if requires_request_body(question):
        lines.append("Khai báo tham số request body với kiểu Pydantic và không đặt mặc định None. "
                     "Đặt tham số bắt buộc trước các tham số có giá trị mặc định.")
    for option, value in requested_response_options(question).items():
        argument = f"{option}={value}" if value else f"{option}=<tên lớp Pydantic đã khai báo>"
        lines.append(f"Truyền {argument} trực tiếp vào decorator route.")
    lines.append("Loại mọi tham số, khóa JSON và giá trị mẫu mà đề bài không yêu cầu.")
    return "\n".join(lines)


def asks_for_code(question: str) -> bool:
    return bool(
        CODE_REQUEST.search(question)
        or (ROUTE.search(question) and re.search(r"\b(?:viết|tạo|write)\b", question, re.I))
    )


def retrieval_query(question: str) -> str:
    focused = question
    if asks_for_code(question):
        focused = " ".join(SEARCH_BOILERPLATE.sub(" ", question).split()).strip(" .,") or question
    terms = [text for pattern, text in SEARCH_TERMS if re.search(pattern, question, re.I)]
    if requested_query_default(question) and not requested_alias(question) and not requires_request_body(question):
        terms.append("query parameters default defaults")
    return " ".join([focused, *terms])
