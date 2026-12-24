from fastapi_doctutor.code_validation import example_problem, repair_route_decorators
from fastapi_doctutor.question import example_requirements


def test_example_checks_names_routes_and_user_supplied_id_without_running_code():
    code = '''
from fastapi import FastAPI

app = FastAPI()

@app.get("/widgets/{widget_id}")
def get_widget(widget_id: str):
    if widget_id == "known":
        return {"widget_id": widget_id}
    raise RuntimeError("This source must not run during static validation")
'''
    question = "GET /widgets/{widget_id} chỉ tìm thấy ID known."
    assert example_problem(code, question) is None
    assert "known" in example_problem(code.replace('"known"', '"widget1"'), question)
    assert "/widgets/" in example_problem(code.replace("/widgets/", "/products/"), question)
    assert "MissingDep" in example_problem("def route(value: MissingDep): return value", "")
    assert "Lỗi cú pháp" in example_problem('@app.get="/widgets")', "")



def test_example_prompt_preserves_routes_keys_and_user_literal():
    hints = example_requirements(
        "GET /products và GET /customers chỉ chấp nhận ID known, trả JSON chỉ có page và size."
    )
    assert '@app.get("/products")' in hints
    assert '@app.get("/customers")' in hints
    assert '["page", "size"]' in hints
    assert '"known"' in hints


def test_repairs_only_the_malformed_decorator_lines_without_changing_literals():
    code = (
        "from fastapi import FastAPI\napp = FastAPI()\n"
        '@app.get="/widgets")\ndef widgets():\n    return "known"\n'
        '@app.get="/products")\ndef products():\n    return "same"\n'
    )
    cleaned = repair_route_decorators(code)
    assert cleaned == code.replace('@app.get=', '@app.get(')
    assert example_problem(cleaned, "GET /widgets và GET /products") is None
    assert repair_route_decorators('note = """\n@app.get="/demo")\n"""') == (
        'note = """\n@app.get="/demo")\n"""'
    )
