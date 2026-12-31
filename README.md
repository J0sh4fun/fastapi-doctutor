# FastAPI DocTutor

FastAPI DocTutor is a retrieval-augmented generation (RAG) assistant for learning FastAPI in Vietnamese. Ask a question in Gradio, Streamlit, or the terminal to get a Vietnamese explanation, a Python example when appropriate, and citations you can open in the official documentation.

The **0.3 beta** indexes **135 sections** from the English FastAPI tutorial at release **`0.128.0`**. It covers path parameters, query parameters, request bodies, response models, dependencies, error handling, testing, routers and larger applications, CORS, and file uploads. Streamlit and the terminal use local Ollama. Gradio on ZeroGPU uses pinned Qwen Transformers checkpoints. BM25 lookup and the reviewed lessons work without a model connection. Opening an original GitHub source link requires an internet connection.

## Quickstart

You need **Python 3.11 or later**, **Ollama**, and an internet connection for the initial package, model, and documentation downloads. The demo uses local models and requires no API key. [Install Python](https://www.python.org/downloads/) · [Install Ollama](https://ollama.com/download)

### 1. Install the project

Run these commands in PowerShell from a parent directory. If you already have a checkout, start with the virtual environment commands from the repository root.

```powershell
git clone https://github.com/J0sh4fun/fastapi-doctutor.git
cd fastapi-doctutor
python -m venv .venv
.\.venv\Scripts\python -m pip install -e '.[test]'
```

The `test` extra installs pytest and pins FastAPI to the same release as the documentation. It is required for the evaluation commands below. For a runtime-only install, use `-e .`.

On macOS or Linux, create the environment with `python3 -m venv .venv`, activate it with `source .venv/bin/activate`, and run `python -m pip install -e '.[test]'`. Use `python` in place of `.\.venv\Scripts\python` for the remaining commands.

### 2. Start Ollama and pull the models

Open the Ollama app or run `ollama serve` in a separate terminal. With the server running, pull both model tags.

```sh
ollama pull qwen3-embedding:0.6b
ollama pull qwen3:4b-instruct-2507-q4_K_M
```

| Model | Purpose |
| --- | --- |
| `qwen3-embedding:0.6b` | Embeds English tutorial passages and Vietnamese questions for vector search. |
| `qwen3:4b-instruct-2507-q4_K_M` | Generates Vietnamese explanations, Python examples, and citation indices. |

### 3. Build the index and launch the demo

```powershell
.\.venv\Scripts\python -X utf8 -m fastapi_doctutor.cli index
.\.venv\Scripts\python -m streamlit run app.py
```

The `index` command downloads the pinned FastAPI archive, expands tutorial Python snippets, and indexes 135 documentation sections. It stores the archive in `data/fastapi/`, the persistent Chroma collection in `data/chroma/`, and the index manifest in `data/index.json`. Rerun `index` to use the ten-topic collection. The command reuses the cached archive and preserves the earlier collection.

Open [FastAPI DocTutor](http://127.0.0.1:8501). Choose a sample or enter a Vietnamese question. Each numbered citation links to the pinned tutorial source and includes an expandable copy of the retrieved passage. The Streamlit server binds to `127.0.0.1` by default.

Use **Chủ đề** to restrict retrieval to one topic. Choose **Tất cả** for questions that span topics, such as combining a path parameter with a JSON request body. Use the copy control on a Python block to copy the example without its explanation or citations.

## Example questions

| Goal | Vietnamese prompt |
| --- | --- |
| Understand an optional query parameter | `Tôi muốn tham số tìm kiếm q có thể bỏ trống và mặc định là None. Viết kiểu dữ liệu thế nào?` |
| Request a runnable example | `Viết một file Python FastAPI có GET /items, với tham số query limit mặc định là 10.` |
| Learn how to return an HTTP error | `Không tìm thấy item theo ID thì dùng HTTPException thế nào để trả lỗi 404?` |
| Combine a path parameter and a request body | `Dùng item_id trên đường dẫn và nhận Pydantic model từ JSON trong cùng route POST thế nào?` |
| Test a route | `Làm sao dùng TestClient kiểm tra mã trạng thái và JSON của một route?` |
| Receive an uploaded file | `UploadFile đọc tệp multipart thế nào?` |
| Try a question outside the indexed topics | `Dùng StaticFiles thế nào để phục vụ tệp tĩnh trong FastAPI?` |

## Command-line usage

Run `search` to inspect which sections rank highest. Run `ask` to generate a cited answer and see separate timings for retrieval and generation.

```powershell
.\.venv\Scripts\python -X utf8 -m fastapi_doctutor.cli search --retriever bm25 --top-k 5 'Dùng HTTPException thế nào để trả lỗi 404?'
.\.venv\Scripts\python -X utf8 -m fastapi_doctutor.cli ask 'Viết một file Python FastAPI có GET /items, với tham số query limit mặc định là 10.'
```

`search` defaults to five passages and `ask` defaults to four. Both accept `--retriever auto`, `vector`, `bm25`, or `hybrid`. Use a positive integer for `--top-k`. Place global options such as `--data-dir` and `--ollama-url` before the subcommand.

`search --retriever bm25` reads the cached archive directly. It can run before building Chroma and with Ollama stopped.

```powershell
.\.venv\Scripts\python -X utf8 -m fastapi_doctutor.cli --data-dir ./data --ollama-url http://127.0.0.1:11434 index
```

## Windows beta through Tailscale Funnel

The Windows candidate uses two Ollama servers on loopback. The CPU server embeds questions for the Chroma index. The Quadro T2000 server runs Qwen 4B Q4 with a 6,144-token context and one active generation. Gradio serves Tra cứu and Bài mẫu directly from the portable corpus on CPU. Use a separate Gradio environment from the FastAPI `0.128.0` test environment.

```powershell
python -m pip install -e . gradio==6.34.0
```

When using the Windows CPU + GPU candidate archive, install `requirements-cpu-gpu-win-py313.lock` with Python 3.13, then run `python -m pip install -e . --no-deps` to use the recorded runtime versions.

Pull both model tags once into a shared cache. Set `OLLAMA_MODELS` to that same directory in both server windows when using a non-default cache. Start embedding in its own PowerShell window.

```powershell
$env:OLLAMA_HOST = '127.0.0.1:11456'
$env:OLLAMA_NO_CLOUD = '1'
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:OLLAMA_VULKAN = '0'
$env:OLLAMA_NUM_PARALLEL = '1'
$env:OLLAMA_MAX_LOADED_MODELS = '1'
ollama serve
```

Start generation in a separate PowerShell window.

```powershell
$env:OLLAMA_HOST = '127.0.0.1:11457'
$env:OLLAMA_NO_CLOUD = '1'
$env:CUDA_VISIBLE_DEVICES = '0'
$env:OLLAMA_LLM_LIBRARY = 'cuda_v12'
$env:OLLAMA_VULKAN = '0'
$env:OLLAMA_NUM_PARALLEL = '1'
$env:OLLAMA_MAX_LOADED_MODELS = '1'
ollama serve
```

Use the following environment for both Gradio and `evaluation.benchmark --app-backend ollama`. The packaged candidate includes the matching portable corpus, Chroma index and index manifest. To rebuild the index, point `OLLAMA_HOST` at the embedding URL before running the `index` command.

```powershell
$env:DOCTUTOR_BACKEND = 'ollama'
$env:DOCTUTOR_OLLAMA_EMBED_URL = 'http://127.0.0.1:11456'
$env:DOCTUTOR_OLLAMA_GENERATE_URL = 'http://127.0.0.1:11457'
$env:DOCTUTOR_DATA_DIR = (Resolve-Path 'data/beta-ollama').Path
$env:DOCTUTOR_PORTABLE_DIR = (Resolve-Path 'data/portable').Path
python -X utf8 gradio_app.py
```

Warm up both servers with one cited AI question before each session. Run `ollama ps` against each host to verify CPU embedding and CUDA offload for generation. Check Tra cứu and Bài mẫu on `http://127.0.0.1:7860`. Use the procedures below for local acceptance and the off-tailnet rehearsal. [CPU + GPU acceptance report](evaluation/REPORT_CPU_GPU_FUNNEL.md)

### CPU rollback

The public beta can run Gradio and a CPU-only Ollama server on the same Windows machine. Use a separate Gradio environment from the FastAPI `0.128.0` test environment.

```powershell
python -m pip install -e . gradio==6.34.0
```

If you are running from the Windows CPU candidate archive, install `requirements-cpu-win-py313.lock` with Python 3.13, then run `python -m pip install -e . --no-deps` to use the recorded runtime versions.

With both model tags pulled, start Ollama in a dedicated PowerShell window. `OLLAMA_MODELS` can point at an existing model cache.

```powershell
$env:OLLAMA_HOST = '127.0.0.1:11437'
$env:OLLAMA_NO_CLOUD = '1'
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:OLLAMA_VULKAN = '0'
$env:OLLAMA_NUM_PARALLEL = '1'
ollama serve
```

Start Gradio with the packaged Chroma index and portable corpus. Clear both per-role addresses so embedding and generation use the CPU server. If the artifacts need rebuilding, run the `index` command and export the portable corpus from the same data directory.

```powershell
$env:OLLAMA_HOST = 'http://127.0.0.1:11437'
Remove-Item Env:DOCTUTOR_OLLAMA_EMBED_URL, Env:DOCTUTOR_OLLAMA_GENERATE_URL -ErrorAction SilentlyContinue
$env:DOCTUTOR_DATA_DIR = (Resolve-Path 'data/beta-ollama').Path
$env:DOCTUTOR_PORTABLE_DIR = (Resolve-Path 'data/portable').Path
$env:DOCTUTOR_BACKEND = 'ollama'
python -X utf8 gradio_app.py
```

Verify CPU placement with `ollama ps` against the rollback server.

### Local acceptance

Run the app with both models initially unloaded for the cold observation. The smoke benchmark records the warm-up separately, then submits pairs from two independent sessions and measures Tra cứu while AI requests are pending. It records queue, processing, response and timeout observations. Use the same Gradio runtime and environment for the acceptance benchmarks. Use the separate FastAPI `0.128.0` test environment for the reviewed examples' HTTP behavior checks.

```powershell
python -X utf8 -m evaluation.funnel_smoke --url 'http://127.0.0.1:7860' --rounds 5 --output data/cpu-gpu-local-latency.json
python -X utf8 -m evaluation.benchmark --dataset evaluation/acceptance_v02.jsonl --app-backend ollama --portable-dir data/portable --answers --code-only --output data/cpu-gpu-acceptance-v02.json
python -X utf8 -m evaluation.benchmark --dataset evaluation/acceptance_v03.jsonl --app-backend ollama --portable-dir data/portable --answers --output data/cpu-gpu-acceptance-v03.json
```

### Funnel rehearsal and beta windows

After local acceptance, expose only the loopback Gradio port. Gradio handles one active AI request and up to six queued requests. Check that Tra cứu and Bài mẫu serve the pinned sources while the AI queue is in use and during AI errors.

Use a signed-in Tailscale client with MagicDNS, HTTPS Certificates, and the `funnel` node attribute for the release machine. HTTPS Certificates is a tailnet-wide setting. The certificate's full hostname appears in public certificate transparency logs when the machine requests a certificate. A `nodeAttrs` entry targeted at the release machine's Tailscale IP limits which device can use Funnel. [Windows installation](https://tailscale.com/docs/install/windows) · [Funnel prerequisites](https://tailscale.com/docs/features/tailscale-funnel) · [HTTPS certificates](https://tailscale.com/docs/how-to/set-up-https-certificates)

In an Administrator PowerShell window, run `tailscale funnel --https=8443 http://127.0.0.1:7860` in the foreground. Open the reported HTTPS URL in two independent browser sessions outside the tailnet. At the end of the rehearsal, press Ctrl+C and check `tailscale funnel status`. If the endpoint is still listed, run `tailscale funnel --https=8443 http://127.0.0.1:7860 off` and check its status again. Confirm from outside the tailnet that the URL no longer serves the app. Repeat the opening and closing checks in the next rehearsal. After acceptance, the project owner can publish the opening time, closing time, and time zone with the URL. [Funnel command reference](https://tailscale.com/docs/reference/tailscale-cli/funnel)

Run the HTTPS smoke benchmark from outside the tailnet, using the Gradio environment. It uses two independent sessions, records the warm-up separately and measures CPU lookup alongside queued AI requests. Client-observed queue and processing times include network delay. Compare total answer time and failures separately.

```powershell
python -X utf8 -m evaluation.funnel_smoke --url 'https://MACHINE.TAILNET.ts.net:8443' --output data/cpu-gpu-funnel-latency.json
```

To restore a working release, stop Funnel, then restart Gradio from the last verified checkout with its matching corpus, Ollama model tags and index. Check lookup and a cited response over loopback before reopening the scheduled window.

On Windows, `scripts/windows-beta-window.ps1` starts both Ollama servers, checks the candidate over loopback, waits for the approved opening time, and confirms the Funnel configuration and HTTPS through a public relay. Use a release JSON with `package` relative to the repository root, `package_sha256`, `opens_at` and `closes_at` as ISO 8601 timestamps with an offset, and `browser_check` set to `passed`. Enable the Tailscale Funnel capability before the window and run PowerShell with access to the Tailscale service. The launcher uses the existing model cache and `data/cpu-gpu-funnel-probe.py`.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/windows-beta-window.ps1 -ReleaseConfig data/release.json -VerifyOnly
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/windows-beta-window.ps1 -ReleaseConfig data/release.json -ReceiptDirectory data/rehearsal-01 -LocalOnly
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/windows-beta-window.ps1 -ReleaseConfig data/release.json -ReceiptDirectory data/rehearsal-02
```

Allow several minutes for preflight. If Windows PowerShell shows **Select** in the title bar, press **Esc** to resume console output and check the latest timestamp before taking further action. Each launch requires a fresh receipt directory. To stop early, create `window.stop` in that directory. Use `-ResumeWindow` with a fresh directory only within the approved window. The launcher still uses the original closing time.

Announce the window after `ready.json`, `funnel-open.json`, and `open.json` record a successful HTTPS check. Check `funnel-closed.json` and `closed.json` at shutdown. The `-LocalOnly` run exercises the same preflight, wait and shutdown on loopback and writes `ready.json` and `finished.json`.

## How retrieval and generation work

```mermaid
flowchart LR
    Docs[FastAPI release archive] --> Ingest[Parse sections and inline Python examples]
    Ingest --> Store[(Local Chroma index)]
    Question[Vietnamese question] --> Rank[Vector and BM25 retrieval]
    Store --> Rank
    Rank --> Generate[LangChain and Ollama]
    Generate --> Validate[Citation and Python checks]
    Validate --> Reply[Vietnamese answer with linked sources]
```

1. **Ingest by section.** The parser preserves headings, Python snippets, the topic, the FastAPI release, and a stable section ID and URL for each passage. The vector index embeds the prose with code blocks removed and retains the complete original passage for retrieval.
2. **Choose a retrieval strategy.** `vector` ranks by semantic similarity in Chroma. `bm25` matches terms and includes Python identifiers for code requests. `hybrid` combines the two rankings using reciprocal rank fusion. The default `auto` uses vector search for explanations. For code requests it preserves candidates from both rankings and prioritizes section titles that match explicit decorator options. Search can add English tutorial terms to Vietnamese queries, and both methods apply a selected topic before ranking.
3. **Generate a grounded reply.** LangChain sends the current question and retrieved passages to Ollama. The model returns separate fields for the explanation, Python code, and citation indices. For explicit requests to use or configure named APIs such as `StaticFiles`, DocTutor checks that the retrieved passages contain the identifier before answering.
4. **Check examples before display.** DocTutor checks Python syntax, undefined names with Pyflakes, and certain explicit requirements such as literal routes, IDs, and alias names. It can request one repair for explicitly requested code. When an optional example fails validation, DocTutor returns the cited explanation immediately. Evaluation covers citation relevance and checks runtime behavior such as parsing JSON input, returning status `422`, and filtering fields through a response model.

## Configuration and troubleshooting

| Setting | Default | When to use it |
| --- | --- | --- |
| `OLLAMA_HOST` | `http://127.0.0.1:11434` | Point the CLI, Streamlit, and benchmark at Ollama on a different host or port. |
| `DOCTUTOR_BACKEND` | Unset | Set to `ollama` to use Ollama in local Gradio. |
| `DOCTUTOR_OLLAMA_EMBED_URL` | Shared Ollama URL | Route index verification and query embedding for Gradio and the Ollama app benchmark. |
| `DOCTUTOR_OLLAMA_GENERATE_URL` | Shared Ollama URL | Route generation and code repair for Gradio and the Ollama app benchmark. |
| `DOCTUTOR_DATA_DIR` | `data/` | Share or relocate the local archive and index. Use an absolute path if you launch commands from different directories. |
| `DOCTUTOR_PORTABLE_DIR` | `data/portable` | Point Gradio at the portable corpus. Pass the same path to the benchmark with `--portable-dir`. |
| `LANGSMITH_TRACING` | Controlled by the environment | The sample configuration sets this to `false` for local development. |
| `DOCTUTOR_EVAL_RESULTS` | `evaluation/results.json` | Select the saved results used by `evaluation/test_examples.py`. |

Dot-source [config.example.ps1](config.example.ps1) from the repository root with `. .\config.example.ps1` to load the sample settings into your current PowerShell session.

- **Ollama connection error.** Start the server and check that `OLLAMA_HOST` matches its address. Run `ollama list` against that server to verify both required model tags.
- **Missing or incompatible index.** Run `index` with the same Ollama endpoint and data directory that the app uses. Rebuild the index if the embedding model digest changes.
- **Slow model loading on a Windows GPU.** To try the CPU configuration used during development, stop the server serving the demo or start a separate server on port `11437` in PowerShell.

  ```powershell
  $env:OLLAMA_HOST = '127.0.0.1:11437'
  $env:OLLAMA_NO_CLOUD = '1'
  $env:CUDA_VISIBLE_DEVICES = '-1'
  $env:OLLAMA_VULKAN = '0'
  ollama serve
  ```

  In the terminal where you run the app or benchmark, set `$env:OLLAMA_HOST = 'http://127.0.0.1:11437'`. If your model cache is elsewhere, set `OLLAMA_MODELS` to its path in the server terminal before starting Ollama.

## Tests and evaluation

### Application tests

```powershell
.\.venv\Scripts\python -m pytest
```

The default pytest suite uses local fixtures and can run with Ollama stopped. It covers corpus parsing, both index formats, ranking, answer and citation handling, code validation, the Streamlit interface, and the HTTP behavior of ten reviewed lessons. GitHub Actions runs the suite on Windows and Linux. A separate Linux job tests Gradio with its compatible FastAPI and Starlette versions. Run live model benchmarks separately.

### Gradio and private ZeroGPU staging

Use a separate Python 3.12 environment for Gradio. The `test` extra pins FastAPI to `0.128.0` for executing examples, while Gradio needs a newer Starlette runtime.

```powershell
python -m pip install -e '.[space]'
python -m fastapi_doctutor.portable --data-dir data --output data/portable
python gradio_app.py
```

The portable build writes the corpus and normalized vectors to `data/portable/`. Its manifest hashes the corpus and records the encoder revision, precision, preprocessing and query instruction. The local Gradio startup uses CPU lookup and lessons. Set `DOCTUTOR_TRANSFORMERS_DEVICE=cpu` or `cuda` to load both checkpoints locally if the machine can run them. `DOCTUTOR_PORTABLE_DIR` selects a different bundle directory.

Prepare the Gradio Space payload with `python -m space.prepare --index data/portable --output data/space-beta`. The payload contains the pinned Space configuration, application, requirements, corpus, vectors and FastAPI documentation license. Upload that directory to a **private Gradio Space** with free ZeroGPU for staging. The temporary `--encoder-only` payload can export `vectors.npz` from a private ZeroGPU Space if local CPU indexing is slow. Download the matching artifact alongside `corpus.json`, then prepare the full Space payload. Only set `DOCTUTOR_ENABLE_EVALUATION=1` on private staging to expose the benchmark endpoints. [ZeroGPU requirements](https://huggingface.co/docs/hub/spaces-zerogpu)

To roll staging back, restore the last verified Space commit, keeping its corpus, vector index and model configuration together. Check CPU lookup and a cited response after the Space returns to Running. [Beta verification report](evaluation/REPORT_V03.md)

Verify `vector`, `bm25`, `hybrid` and `auto` on the six- and ten-topic profiles using the same encoder and rows. Keep the v0.2 dataset unchanged. The v0.3 set contains 20 questions for the new topics, including four code cases, plus ten questions beyond the beta corpus. CORS is in scope for v0.3 and remains out of scope only in the six-topic historical profile.

```powershell
python -m evaluation.benchmark --dataset evaluation/acceptance_v02.jsonl --portable-dir data/portable --compare-core --space OWNER/PRIVATE-SPACE --output data/beta-regression.json --answers --code-only
python -m evaluation.benchmark --dataset evaluation/acceptance_v03.jsonl --portable-dir data/portable --space OWNER/PRIVATE-SPACE --output data/beta-acceptance.json --answers
```

Use the regular Ollama commands below for a separate local run. With a portable bundle and no `--space`, the benchmark compares retrieval using the local Transformers encoder.

If ZeroGPU refuses a request because of quota, the benchmark saves completed rows and stops generation. Rerun the same command with `--resume` after the quota resets. Resume requires the same Space revision, dataset, profile, index and answer mode.

### Compare retrieval and regenerate answers

Start Ollama and build the index first. The benchmark reports **Hit@5**, the number or share of questions with an expected source among the first five results, and **MRR@5**, which rewards finding that source earlier. It saves rankings, model digests, package versions, and the dataset checksum in JSON.

```powershell
.\.venv\Scripts\python -X utf8 evaluation/benchmark.py --dataset evaluation/dev_v02.jsonl --output data/v02-dev-rerun.json
.\.venv\Scripts\python -X utf8 evaluation/benchmark.py --dataset evaluation/acceptance_v02.jsonl --output data/v02-holdout-rerun.json --answers
```

`--answers` adds generation for questions marked as code checks or out of scope. Use `--answers --code-only` to limit generation to code questions. `--strategy` changes which retriever supplies context for generation while the benchmark still compares all four strategies. Keep development questions separate from the held-out datasets.

### Recheck reviewed Python examples

Run saved, reviewed examples through FastAPI's `TestClient` to check status codes, JSON bodies, and any expected headers. The v0.2 suite also reads the HTTP method and sends a JSON request body when a case supplies one.

```powershell
$env:DOCTUTOR_EVAL_RESULTS = (Resolve-Path 'evaluation/v02_results.json').Path
.\.venv\Scripts\python -m pytest -q evaluation/test_examples.py
Remove-Item Env:DOCTUTOR_EVAL_RESULTS
```

The evaluation suite executes code whose SHA-256 matches its companion `*.reviewed_examples.json` file. Review newly generated code before preparing its companion review file. The default historical file, `evaluation/results.json`, preserves the original Week 3 examples, including three behavior failures. To run the updated regression examples, select `evaluation/regression_results.json` instead.

The saved v0.2 run has nine reviewed examples that pass and one recorded failure, `c31`, where the assistant withheld its Python example after the required decorator option was missing.

### Recorded results

Version 0.2 reached **39/40 Hit@5** with `auto`, **9/10** code examples with supporting citations and passing behavior checks, and **10/10** insufficient-evidence responses on the six-topic held-out set. The report also compares retrieval on the original v0.1 questions. [v0.2 acceptance report](evaluation/REPORT_V02.md)

### v0.1 baseline

| V2 retriever | Hit@5 | MRR@5 | Expected source in code context |
| --- | ---: | ---: | ---: |
| Auto | **19/20** | 0.7292 | **5/5** |
| Vector | 16/20 | 0.5558 | 1/5 |
| BM25 | 19/20 | **0.7792** | **5/5** |
| Hybrid | 16/20 | 0.5850 | 2/5 |

All five V2 code examples cited a supporting source and passed the HTTP behavior checks. Four met every reviewed requirement. The remaining example used `PagingDep` for the shared dependency alias requested as `Paging`. The older code-question regression also passed all five source and behavior checks.

The initial V2 run returned the insufficient-documentation message for one of three out-of-scope questions. After the exact API-name check was added, the original three and a separate set of three new questions each scored **3/3**. The reports explain the datasets and link to per-question results and review notes. [V2 evaluation report](evaluation/REPORT_V2.md) · [Week 3 baseline report](evaluation/REPORT.md)

## Repository layout

```text
app.py                       Streamlit application
src/fastapi_doctutor/
  cli.py                     Index, search, and ask commands
  corpus.py                  Versioned archive and section parsing
  retrieval.py               Vector, BM25, hybrid, and auto ranking
  question.py                Code request and requirement extraction
  rag.py                     Index persistence, generation, and citations
  code_validation.py         Static checks for Python examples
tests/                       Application tests and fixtures
evaluation/                  Questions, benchmark, reviewed examples, and reports
data/                        Local archive and Chroma index, ignored by Git
config.example.ps1           Local configuration example
pyproject.toml               Dependencies, package metadata, and pytest settings
```

For contribution conventions, test naming, and pull request expectations, see the [repository guidelines](AGENTS.md).
