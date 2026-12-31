"""Small reviewed examples for browsing without the answer model."""

from dataclasses import dataclass
from textwrap import dedent


@dataclass(frozen=True)
class Lesson:
    source: str
    exercise: str
    example: str

    @property
    def code(self) -> str:
        return dedent(self.example).strip()


LESSONS = {
    "path-params": Lesson("path-params#data-validation", "Thử GET /items/7 rồi GET /items/sai.", """
        from fastapi import FastAPI

        app = FastAPI()

        @app.get("/items/{item_id}")
        def read_item(item_id: int):
            return {"item_id": item_id}
    """),
    "query-params": Lesson("query-params#defaults", "Thử GET /items và GET /items?limit=3.", """
        from fastapi import FastAPI

        app = FastAPI()

        @app.get("/items")
        def list_items(limit: int = 10):
            return {"limit": limit}
    """),
    "body": Lesson("body#declare-it-as-a-parameter", 'Gửi JSON {"title": "Học FastAPI"} tới POST /notes.', """
        from fastapi import FastAPI
        from pydantic import BaseModel

        app = FastAPI()

        class Note(BaseModel):
            title: str

        @app.post("/notes")
        def create_note(note: Note):
            return note
    """),
    "response-model": Lesson("response-model#fastapi-data-filtering", "Gọi GET /profile và quan sát hai trường trong JSON.", """
        from fastapi import FastAPI
        from pydantic import BaseModel

        app = FastAPI()

        class Profile(BaseModel):
            id: int
            name: str

        @app.get("/profile", response_model=Profile)
        def profile():
            return {"id": 7, "name": "An", "internal_tag": "draft"}
    """),
    "dependencies": Lesson("dependencies#share-annotated-dependencies", "Thử GET /notes?page=2 và GET /tasks?page=2.", """
        from typing import Annotated

        from fastapi import Depends, FastAPI

        app = FastAPI()

        def read_page(page: int = 1):
            return page

        Page = Annotated[int, Depends(read_page)]

        @app.get("/notes")
        def notes(page: Page):
            return {"page": page}

        @app.get("/tasks")
        def tasks(page: Page):
            return {"page": page}
    """),
    "handling-errors": Lesson("handling-errors#raise-an-httpexception-in-your-code", "Thử GET /items/1 rồi GET /items/2.", """
        from fastapi import FastAPI, HTTPException

        app = FastAPI()

        @app.get("/items/{item_id}")
        def read_item(item_id: int):
            if item_id != 1:
                raise HTTPException(status_code=404, detail="Item not found")
            return {"item_id": item_id}
    """),
    "testing": Lesson("testing#using-testclient", "Lưu thành `test_demo.py` và chạy `python -m pytest test_demo.py`.", """
        from fastapi import FastAPI
        from fastapi.testclient import TestClient

        app = FastAPI()

        @app.get("/ping")
        def ping():
            return {"ready": True}

        def test_ping():
            with TestClient(app) as client:
                response = client.get("/ping")
            assert response.status_code == 200
            assert response.json() == {"ready": True}
    """),
    "bigger-applications": Lesson("bigger-applications#include-the-apirouters-for-users-and-items", "Gọi GET /v1/books. Prefix đến từ `include_router`.", """
        from fastapi import APIRouter, FastAPI

        app = FastAPI()
        router = APIRouter()

        @router.get("/books")
        def books():
            return {"books": []}

        app.include_router(router, prefix="/v1", tags=["books"])
    """),
    "cors": Lesson("cors#cors-preflight-requests", "Gửi OPTIONS /status với Origin `https://ui.example` và Access-Control-Request-Method `GET`.", """
        from fastapi import FastAPI
        from fastapi.middleware.cors import CORSMiddleware

        app = FastAPI()
        app.add_middleware(
            CORSMiddleware,
            allow_origins=["https://ui.example"],
            allow_methods=["GET"],
        )

        @app.get("/status")
        def status():
            return {"ready": True}
    """),
    "request-files": Lesson("request-files#uploadfile", "Cài `python-multipart`, rồi gửi POST /upload dưới dạng multipart với trường `file`.", """
        from fastapi import FastAPI, UploadFile

        app = FastAPI()

        @app.post("/upload")
        async def upload(file: UploadFile):
            data = await file.read()
            return {"filename": file.filename, "size": len(data)}
    """),
}
