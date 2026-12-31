"""Static checks for Python examples. These checks do not execute the code."""

import ast
import re
from collections.abc import Iterator

from pyflakes.checker import Checker
from pyflakes.messages import UndefinedLocal, UndefinedName

from .question import (
    STANDALONE_EXAMPLE,
    TEST_FUNCTION,
    requested_alias,
    requested_id,
    requested_query_default,
    requested_response_options,
    requested_route_definition,
    requested_routes,
    requested_upload_field,
    requires_request_body,
)

ROUTE_DECORATOR_TYPO = re.compile(
    r"^([ \t]*@\w+\.(?:get|post|put|patch|delete|head|options))"
    r"[ \t]*=[ \t]*(?=['\"])"
)
ROUTE_METHODS = {"get", "post", "put", "patch", "delete", "head", "options", "trace", "api_route"}
ENCODED_LINE_OR_STRING = re.compile(
    r"(?P<string>'''(?:\\.|(?!''').)*'''|\"\"\"(?:\\.|(?!\"\"\").)*\"\"\"|"
    r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\")|\\r\\n|\\n",
    re.DOTALL,
)


def restore_encoded_newlines(code: str) -> str:
    """Restore double-encoded line breaks while preserving Python string literals."""
    if "\n" in code or r"\n" not in code:
        return code
    try:
        ast.parse(code)
    except SyntaxError:
        pass
    else:
        return code

    return ENCODED_LINE_OR_STRING.sub(lambda match: match["string"] or "\n", code)


def repair_route_decorators(code: str) -> str:
    """Repair a malformed literal decorator only on Python's reported syntax-error line."""
    lines = code.splitlines(keepends=True)
    candidate = code
    for _ in lines:
        try:
            ast.parse(candidate)
            return candidate
        except SyntaxError as exc:
            if exc.lineno is None or not 1 <= exc.lineno <= len(lines):
                break
            index = exc.lineno - 1
            line, changed = ROUTE_DECORATOR_TYPO.subn(r"\1(", lines[index])
            if not changed:
                break
            try:
                ast.parse(line.lstrip()[1:], mode="eval")
            except SyntaxError:
                if "#" not in line:
                    body = line.rstrip("\r\n")
                    line = body + ")" + line[len(body):]
            lines[index] = line
            candidate = "".join(lines)
    return code


def _parameter_defaults(args: ast.arguments) -> Iterator[tuple[ast.arg, ast.expr | None]]:
    yield from zip(reversed((*args.posonlyargs, *args.args)), reversed(args.defaults))
    yield from zip(args.kwonlyargs, args.kw_defaults, strict=True)


def _has_query_default(tree: ast.AST, name: str, default: str) -> bool:
    for function in ast.walk(tree):
        if not isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for parameter, value in _parameter_defaults(function.args):
            if parameter.arg != name or value is None:
                continue
            if isinstance(value, ast.Call) and isinstance(value.func, ast.Name) and value.func.id == "Query":
                value = next((kw.value for kw in value.keywords if kw.arg == "default"), None) or (
                    value.args[0] if value.args else None
                )
            if value is not None and ast.unparse(value) == default:
                return True
    return False


def _is_upload_file(annotation: ast.expr | None) -> bool:
    return annotation is not None and any(
        isinstance(node, (ast.Name, ast.Attribute)) and ast.unparse(node).split(".")[-1] == "UploadFile"
        for node in ast.walk(annotation)
    )


def _accepts_upload_field(args: ast.arguments, field: str) -> bool:
    defaults = {arg.arg: value for arg, value in _parameter_defaults(args)}
    for arg in (*args.posonlyargs, *args.args, *args.kwonlyargs):
        file_options = [
            node for expression in (arg.annotation, defaults.get(arg.arg)) if expression is not None
            for node in ast.walk(expression) if isinstance(node, ast.Call)
            and ast.unparse(node.func).split(".")[-1] == "File"
        ]
        if not file_options and not _is_upload_file(arg.annotation):
            continue
        alias = next((kw.value for call in file_options for kw in call.keywords if kw.arg == "alias"), None)
        if isinstance(alias, ast.Constant) and alias.value == field:
            return True
        if alias is None and arg.arg == field:
            return True
    return False


def _awaits_sync_upload_method(function: ast.AST) -> bool:
    if not isinstance(function, ast.AsyncFunctionDef):
        return False
    parameters = (*function.args.posonlyargs, *function.args.args, *function.args.kwonlyargs)
    uploads = {parameter.arg for parameter in parameters if _is_upload_file(parameter.annotation)}
    for node in ast.walk(function):
        match node:
            case ast.Await(value=ast.Call(func=ast.Attribute(
                value=ast.Attribute(value=ast.Name(id=name), attr="file"), attr=method,
            ))):
                if name in uploads and method in ("read", "seek", "write", "close"):
                    return True
    return False


def _literal_route_path(decorator: ast.Call) -> str | None:
    path = decorator.args[0] if decorator.args else next(
        (keyword.value for keyword in decorator.keywords if keyword.arg == "path"), None,
    )
    return path.value if isinstance(path, ast.Constant) and isinstance(path.value, str) else None


def example_problem(code: str, question: str) -> str | None:
    try:
        tree = ast.parse(code)
        compile(tree, "<FastAPI example>", "exec")
    except SyntaxError as exc:
        return f"Lỗi cú pháp ở dòng {exc.lineno}: {exc.msg}."

    for message in Checker(tree).messages:
        if isinstance(message, (UndefinedName, UndefinedLocal)):
            return f"Tên chưa khai báo ở dòng {message.lineno}: {message.message % message.message_args}."

    expected = set(requested_routes(question))
    if expected and STANDALONE_EXAMPLE.search(question):
        bindings = {
            node.id for node in ast.walk(tree) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)
        }
        if "app" not in bindings:
            return "Ví dụ chạy độc lập phải khai báo biến app = FastAPI()."
    if "include_router" in question and not any(
        isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "include_router"
        for node in ast.walk(tree)
    ):
        return "Gắn APIRouter vào app bằng app.include_router với prefix được yêu cầu."
    if test := TEST_FUNCTION.search(question):
        tests = {node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
        if test[1] not in tests:
            return f"Thiếu hàm kiểm thử {test[1]}."
    declared = {
        (node.func.attr, path): (function, node)
        for function in ast.walk(tree)
        if isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef))
        for node in function.decorator_list
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and (path := _literal_route_path(node)) is not None
    }
    # Check literal route decorators when the example declares routes this way.
    if (declared or STANDALONE_EXAMPLE.search(question)) and (missing := expected - declared.keys()):
        method, path = sorted(missing)[0]
        return f"Thiếu route đúng theo đề bài: {method.upper()} {path}."
    if definition := requested_route_definition(question):
        function_type = ast.AsyncFunctionDef if definition == "async def" else ast.FunctionDef
        for route, (function, _) in declared.items():
            if route[0] in ROUTE_METHODS and (not expected or route in expected):
                if not isinstance(function, function_type):
                    return f"Khai báo hàm xử lý route được yêu cầu bằng `{definition}`."

    if item_id := requested_id(question):
        values = {node.value for node in ast.walk(tree) if isinstance(node, ast.Constant)}
        if item_id not in values:
            return f"Ví dụ phải giữ nguyên ID do người hỏi cung cấp: {item_id}."
    if query := requested_query_default(question):
        name, annotation, default = query
        if not _has_query_default(tree, name, default):
            return f"Giữ khai báo query parameter {name}: {annotation} = {default} theo đề bài."
    if field := requested_upload_field(question):
        if not any(
            _accepts_upload_field(function.args, field)
            for route, (function, _) in declared.items() if not expected or route in expected
        ):
            return f"Giữ đúng tên trường multipart {field} trong chữ ký route hoặc qua File(alias={field!r})."
    if any(_awaits_sync_upload_method(function) for function, _ in declared.values()):
        return "Dùng phương thức async trực tiếp trên UploadFile, ví dụ await upload.read(). Thuộc tính upload.file là tệp đồng bộ."
    if requires_request_body(question):
        models = {
            node.name for node in tree.body if isinstance(node, ast.ClassDef)
            if any(ast.unparse(base) in ("BaseModel", "pydantic.BaseModel") for base in node.bases)
        }
        for route, (function, _) in declared.items():
            if expected and route not in expected:
                continue
            for parameter, value in _parameter_defaults(function.args):
                if (
                    isinstance(parameter.annotation, ast.Name) and parameter.annotation.id in models
                    and isinstance(value, ast.Constant) and value.value is None
                ):
                    return (f"Tham số body {parameter.arg} phải bắt buộc. Bỏ = None và đặt tham số này "
                            "trước các tham số có giá trị mặc định.")
    for option, value in requested_response_options(question).items():
        if not any(
            keyword.arg == option
            and (ast.unparse(keyword.value) == value if value else ast.unparse(keyword.value) != "None")
            for route, (_, decorator) in declared.items() if not expected or route in expected
            for keyword in decorator.keywords
        ):
            argument = f"{option}={value}" if value else f"{option}=<lớp Pydantic đã khai báo>"
            return f"Khai báo {argument} trong decorator route."
    if alias := requested_alias(question):
        if not any(
            isinstance(node, ast.Name) and node.id == alias and isinstance(node.ctx, ast.Store)
            for node in ast.walk(tree)
        ):
            return f"Ví dụ phải khai báo alias có tên {alias}."
        for route in expected & declared.keys():
            function, _ = declared[route]
            annotations = (
                parameter.annotation
                for parameter in (*function.args.posonlyargs, *function.args.args, *function.args.kwonlyargs)
            )
            if not any(isinstance(annotation, ast.Name) and annotation.id == alias for annotation in annotations):
                method, path = route
                return f"Hàm của {method.upper()} {path} phải dùng alias {alias} làm kiểu tham số."
    return None
