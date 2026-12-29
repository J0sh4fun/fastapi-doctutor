import pytest
from fastapi.testclient import TestClient

from fastapi_doctutor.corpus import TOPICS
from fastapi_doctutor.lessons import LESSONS

CASES = {
    "path-params": ("GET", "/items/7", {}, {"item_id": 7}),
    "query-params": ("GET", "/items", {}, {"limit": 10}),
    "body": ("POST", "/notes", {"json": {"title": "FastAPI"}}, {"title": "FastAPI"}),
    "response-model": ("GET", "/profile", {}, {"id": 7, "name": "An"}),
    "dependencies": ("GET", "/tasks?page=2", {}, {"page": 2}),
    "handling-errors": ("GET", "/items/2", {}, {"detail": "Item not found"}),
    "testing": ("GET", "/ping", {}, {"ready": True}),
    "bigger-applications": ("GET", "/v1/books", {}, {"books": []}),
    "cors": ("GET", "/status", {"headers": {"Origin": "https://ui.example"}}, {"ready": True}),
    "request-files": ("POST", "/upload", {"files": {"file": ("hello.txt", b"hi")}}, {"filename": "hello.txt", "size": 2}),
}


@pytest.mark.parametrize("topic", TOPICS)
def test_each_reviewed_lesson_runs(topic):
    lesson = LESSONS[topic]
    assert lesson.source.startswith(topic + "#")
    method, path, kwargs, expected = CASES[topic]
    namespace = {"__name__": "reviewed_lesson"}
    exec(compile(lesson.code, f"<lesson:{topic}>", "exec"), namespace)
    with TestClient(namespace["app"]) as client:
        response = client.request(method, path, **kwargs)
    assert response.status_code == (404 if topic == "handling-errors" else 200)
    assert response.json() == expected
    if topic == "testing":
        namespace["test_ping"]()
    if topic == "cors":
        assert response.headers["access-control-allow-origin"] == "https://ui.example"
