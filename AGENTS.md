# Repository Guidelines

## Project Structure

FastAPI DocTutor answers Vietnamese programming questions using a pinned release of the official FastAPI documentation. See [Tests and evaluation](README.md#tests-and-evaluation) for the current acceptance criteria and the [beta handoff report](evaluation/REPORT_BETA2.md) for recorded results.

- `src/fastapi_doctutor/` for document ingestion, retrieval, and answer generation. The Streamlit entry point is `app.py` at the repository root.
- `tests/` for pytest tests and small fixtures, such as a documentation section with an embedded Python example.
- `evaluation/` for JSONL questions, expected source sections, and expected code behavior. Keep development questions separate from the acceptance set.
- `data/` for downloaded documentation and generated Chroma indexes. Keep these local and record the source release so contributors can rebuild the index.

## Local Development

With Ollama installed, download the planned models once:

```sh
ollama pull qwen3-embedding:0.6b
ollama pull qwen3:4b-instruct-2507-q4_K_M
```

The first model embeds questions and documentation. The second generates answers. See [README.md](README.md) for setup and CLI commands. Run `python -m streamlit run app.py` to start the demo and `python -m pytest` to test the project.

## Coding Style

Use four-space indentation, `snake_case` for Python modules and functions, and `PascalCase` for classes. Preserve the FastAPI release, section identifier, and source URL on each indexed passage so citations remain traceable.

## Testing and Evaluation

Name test files `test_*.py` and test functions `test_*`. Compare `auto`, vector, BM25, and hybrid retrieval on the v0.2 held-out questions in `evaluation/acceptance_v02.jsonl`. Use `auto` to report the three release criteria.

- At least 36 of 40 questions retrieve an accepted section in the top five.
- At least nine of ten code answers cite supporting text, pass the expected behavior checks against the pinned FastAPI release, and honor explicit example requirements.
- All ten out-of-scope answers acknowledge insufficient documentation.

## Commits and Pull Requests

Follow [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/). Use a short imperative subject such as `fix(ingestion): preserve section anchors`. The scope is optional. Enable the shared template in a new checkout with `git config --local commit.template .github/commit_template.md`.

In pull requests, describe the changed behavior, link any related issue, and list the checks run. Include before-and-after retrieval results for ranking changes or a screenshot for visible UI changes.
