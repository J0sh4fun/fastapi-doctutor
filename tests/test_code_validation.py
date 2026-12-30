from fastapi_doctutor.code_validation import example_problem, repair_route_decorators, restore_encoded_newlines
from fastapi_doctutor.question import example_requirements, retrieval_query


def test_standalone_apirouter_example_must_attach_router_to_app():
    question = "Viết file Python dùng APIRouter tạo GET /books và include_router với prefix /api."
    code = (
        "from fastapi import APIRouter, FastAPI\napp = FastAPI()\nrouter = APIRouter()\n"
        '@router.get("/books")\ndef books():\n    return {}\n'
    )
    assert "app.include_router" in example_problem(code, question)
    assert example_problem(code + 'app.include_router(router, prefix="/api")\n', question) is None


def test_upload_field_accepts_matching_parameter_or_fastapi_alias():
    question = "Viết file Python cho POST /archive, nhận multipart trường `document` bằng UploadFile."
    template = (
        "from fastapi import FastAPI, File, UploadFile\napp = FastAPI()\n"
        '@app.post("/archive")\ndef archive(%s):\n    return {}\n'
    )
    assert "document" in example_problem(template % "file: UploadFile", question)
    assert example_problem(template % "document: UploadFile", question) is None
    assert example_problem(template % "file: UploadFile = File(alias='document')", question) is None
    assert "document" in example_problem(template % "document: UploadFile = File(alias='wrong')", question)
    assert "document" in example_problem(template % "document: str", question)


def test_query_defaults_boost_does_not_displace_dependency_evidence():
    contract = "query parameter limit kiểu int, mặc định 3."
    assert "query parameters default defaults" in retrieval_query(f"Viết file Python với {contract}")
    assert "query parameters default defaults" not in retrieval_query(f"Dùng alias PageDep với Depends và {contract}")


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


def test_dependency_alias_must_be_used_in_the_requested_routes():
    code = '''
from typing import Annotated
from fastapi import Depends, FastAPI
app = FastAPI()
def parse(limit: int = 7):
    return limit
PageDep = Annotated[int, Depends(parse)]
@app.get("/list")
def entries(limit: PageDep):
    return {"limit": limit}
@app.get("/search")
def search(limit: PageDep):
    return {"limit": limit}
'''
    question = "Dùng alias `PageDep` với Depends cho GET /list và GET /search."
    assert example_problem(code, question) is None
    assert "GET /search" in example_problem(code.replace("def search(limit: PageDep)", "def search(limit: int)"), question)
    assert "limit: int = 3" in example_requirements("Viết file Python với query parameter limit kiểu int, mặc định 3.")


def test_checks_explicit_response_model_decorator_options():
    code = '''
from fastapi import FastAPI
app = FastAPI()
@app.get("/list", response_model=dict, response_model_exclude_unset=True)
def entries():
    return {}
'''
    question = "Viết file Python cho GET /list. Dùng response_model và bật response_model_exclude_unset."
    assert example_problem(code, question) is None
    assert "response_model=" in example_problem(code.replace(", response_model=dict", ""), question)
    assert "response_model_exclude_unset=True" in example_problem(code.replace("unset=True", "unset=False"), question)
    assert "response_model=" not in example_requirements("Viết file Python không dùng response_model.")


def test_checks_query_default_without_requiring_one_fastapi_spelling():
    prelude = "from fastapi import FastAPI, Query\napp = FastAPI()\n@app.get('/prices')\n"
    question = "Viết file Python cho GET /prices với query parameter offset kiểu int, mặc định 7."
    for value in ("7", "Query(7)", "Query(default=7)"):
        assert example_problem(prelude + f"def prices(offset: int = {value}): return offset", question) is None
    assert "offset: int = 7" in example_problem(prelude + "def prices(offset: int = 100): return offset", question)


def test_required_pydantic_body_cannot_default_to_none():
    code = '''
from fastapi import FastAPI
from pydantic import BaseModel
app = FastAPI()
class Update(BaseModel):
    name: str
@app.post("/update")
def update(data: Update = None):
    return data
'''
    question = "Viết file Python cho POST /update với request body Pydantic có name bắt buộc."
    assert "Tham số body data phải bắt buộc" in example_problem(code, question)
    assert example_problem(code.replace("Update = None", "Update"), question) is None
    assert example_problem(code, "Cho request body tùy chọn, nhưng nếu gửi thì name bắt buộc.") is None


def test_checks_that_await_uses_the_async_upload_file_method():
    code = '''
from fastapi import FastAPI, UploadFile
app = FastAPI()
@app.post("/documents")
async def store_document(document: UploadFile):
    content = await document.read()
    return {"size": len(content)}
'''
    question = "Viết file Python cho POST /documents nhận multipart trường document bằng UploadFile."
    assert example_problem(code, question) is None
    assert "tệp đồng bộ" in example_problem(code.replace("document.read()", "document.file.read()"), question)
    assert "await upload.read()" in example_requirements(question)


def test_restores_model_line_breaks_without_changing_string_literals():
    encoded = r'from fastapi import FastAPI\napp = FastAPI()\n@app.get="/demo")\ndef demo():\n    return "one\ntwo"'
    code = repair_route_decorators(restore_encoded_newlines(encoded))
    assert '@app.get("/demo")\ndef demo():' in code
    assert code.endswith(r'return "one\ntwo"')
    assert example_problem(code, "GET /demo") is None
    assert restore_encoded_newlines(r'value = "one\ntwo"') == r'value = "one\ntwo"'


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
    incomplete = '@app.get="/summary", response_model=dict, response_model_exclude_unset=True\n'
    code = incomplete + "def summary():\n    return {}\n"
    assert repair_route_decorators(code).splitlines()[0] == (
        '@app.get("/summary", response_model=dict, response_model_exclude_unset=True)'
    )
