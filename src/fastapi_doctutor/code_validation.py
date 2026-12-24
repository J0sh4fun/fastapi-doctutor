"""Static checks for Python examples. These checks do not execute the code."""

import ast
import re

from pyflakes.checker import Checker
from pyflakes.messages import UndefinedLocal, UndefinedName

from .question import requested_id, requested_routes

ROUTE_DECORATOR_TYPO = re.compile(
    r"^([ \t]*@\w+\.(?:get|post|put|patch|delete|head|options))"
    r"[ \t]*=[ \t]*(?=['\"][^\n]*\)[ \t]*(?:#.*)?$)"
)


def repair_route_decorators(code: str) -> str:
    """Correct a misplaced equals sign only on Python's reported syntax-error line."""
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
            lines[index] = line
            candidate = "".join(lines)
    return code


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
    declared = {
        (node.func.attr, node.args[0].value)
        for function in ast.walk(tree)
        if isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef))
        for node in function.decorator_list
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.args
        and isinstance(node.args[0], ast.Constant)
        and isinstance(node.args[0].value, str)
    }
    # Check literal route decorators when the example declares routes this way.
    if declared and (missing := expected - declared):
        method, path = sorted(missing)[0]
        return f"Thiếu route đúng theo đề bài: {method.upper()} {path}."

    if item_id := requested_id(question):
        values = {node.value for node in ast.walk(tree) if isinstance(node, ast.Constant)}
        if item_id not in values:
            return f"Ví dụ phải giữ nguyên ID do người hỏi cung cấp: {item_id}."
    return None
