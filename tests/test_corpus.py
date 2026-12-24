from zipfile import ZipFile

from fastapi_doctutor.corpus import FASTAPI_VERSION, TOPICS, TUTORIAL, load_sections


def test_keeps_examples_with_sections_and_preserves_original_line_links(tmp_path):
    archive_path = tmp_path / "fastapi.zip"
    root = f"fastapi-{FASTAPI_VERSION}"
    with ZipFile(archive_path, "w") as archive:
        for topic, filename in TOPICS.items():
            archive.writestr(
                f"{root}/{TUTORIAL}/{filename}",
                f"""# {topic} {{ #overview }}

Introductory text.

## Example {{ #example }}

{{* ../../docs_src/example.py hl[1] *}}

~~~md
## This is sample text inside a fence
~~~

## Another section {{ #another-section }}

Separate content.
""",
            )
        archive.writestr(f"{root}/docs_src/example.py", 'print("FastAPI")\n')

    documents = load_sections(archive_path)
    assert len(documents) == 9
    example = documents[1]
    assert '~~~python\nprint("FastAPI")\n~~~' in example.page_content
    assert "## This is sample text inside a fence" in example.page_content
    assert "Separate content" not in example.page_content
    assert example.metadata["section_id"] == "query-params#example"
    assert example.metadata["fastapi_version"] == FASTAPI_VERSION
    assert example.metadata["source_url"].endswith("/query-params.md#L5")
    assert example.metadata["docs_url"].endswith("/query-params/#example")
    assert documents[2].metadata["source_url"].endswith("/query-params.md#L13")
