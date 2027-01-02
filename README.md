# FastAPI DocTutor

FastAPI DocTutor is a Vietnamese-language assistant for the official FastAPI tutorial and documents you upload. The **0.4 beta** adds a local document library in Gradio alongside the built-in FastAPI tutor, which indexes **135 sections** from the English tutorial at **`0.128.0`**.

| I want to… | Start here |
| --- | --- |
| Run the local demo with Ollama | [Quickstart](#quickstart) |
| Inspect retrieval or ask from a terminal | [Command-line usage](#command-line-usage) |
| Run Gradio for lookup, lessons, and AI | [Run Gradio locally](#run-gradio-locally) |
| Ask questions about my own files | [Ask about your documents](#ask-about-your-documents) |
| Host or restore a timed Windows beta | [Windows beta through Tailscale Funnel](#windows-beta-through-tailscale-funnel) |
| Reproduce the test and benchmark results | [Tests and evaluation](#tests-and-evaluation) |

## Quickstart

Use **Python 3.11 or later**, Git, and Ollama. The initial setup downloads Python packages, two model tags, and the pinned FastAPI archive. The local Ollama workflow runs without an API key. Cached models, documentation, and indexes can be reused offline. Following a source link in your browser requires internet access. [Python downloads](https://www.python.org/downloads/) · [Ollama downloads](https://ollama.com/download)

### Install the project

Run the clone command for a fresh checkout. Run all remaining project commands from the repository root.

```sh
git clone https://github.com/J0sh4fun/fastapi-doctutor.git
cd fastapi-doctutor
```

Set up the environment with Windows PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e '.[test]'
```

On macOS or Linux, activate the environment in your shell.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[test]'
```

If PowerShell blocks activation, use `.\.venv\Scripts\python.exe` in place of `python` and `python -m fastapi_doctutor.cli` in place of `fastapi-doctutor`. Use `python -m pip install -e .` for a runtime-only installation. The `test` extra installs pytest, multipart support, and FastAPI `0.128.0` for running the reviewed examples.

### Start Ollama and pull the models

Start the Ollama app or run `ollama serve` in a separate terminal. Then pull these exact tags into the model cache used by that server.

```sh
ollama pull qwen3-embedding:0.6b
ollama pull qwen3:4b-instruct-2507-q4_K_M
ollama list
```

| Model | Role |
| --- | --- |
| `qwen3-embedding:0.6b` | Embeds English tutorial passages and Vietnamese questions for vector search. |
| `qwen3:4b-instruct-2507-q4_K_M` | Generates Vietnamese explanations, Python examples, and citation indices. |

### Build the index and start Streamlit

```sh
fastapi-doctutor index
python -m streamlit run app.py
```

The index command downloads the FastAPI archive to `data/fastapi/`, expands the tutorial's embedded Python snippets, and writes a Chroma collection under `data/chroma/`. The manifest at `data/index.json` records the release, section count, collection, and embedding model digest. Rerun `index` when switching to the ten-topic corpus or when the embedding model digest changes. The command reuses the cached archive and can reuse sections in a matching collection.

Open [DocTutor in Streamlit](http://127.0.0.1:8501). Select **Tất cả** (All topics) for a question that spans chapters, or choose a **Chủ đề** (Topic) to narrow retrieval. Numbered citations open the pinned GitHub source. You can also expand the cited passage in Streamlit and copy a Python block separately.

## Example questions

The indexed tutorial covers path parameters, query parameters, request bodies, response models, dependencies, error handling, testing, larger applications and routers, CORS, and file uploads.

| Goal | Vietnamese prompt |
| --- | --- |
| Make a query parameter optional | `Tôi muốn tham số tìm kiếm q có thể bỏ trống và mặc định là None. Khai báo thế nào?` |
| Request a standalone Python example | `Viết một file Python FastAPI có GET /items, với tham số query limit kiểu int mặc định là 10.` |
| Combine a path parameter and a request body | `Dùng item_id trên đường dẫn và nhận Pydantic model từ JSON trong cùng route POST thế nào?` |
| Test a synchronous route | `Làm sao dùng TestClient gọi endpoint đồng bộ và kiểm tra response.status_code?` |
| Return an error with a custom header | `Viết file Python cho GET /maintenance. Raise HTTPException với status 429, detail Slow down, và header Retry-After mang giá trị 20.` |
| Choose an upload type | `Dùng UploadFile hay bytes nếu tệp tải lên có thể lớn?` |
| Check the limits of the indexed corpus | `Dùng StaticFiles thế nào để phục vụ tệp tĩnh trong FastAPI?` |

## Command-line usage

```sh
fastapi-doctutor search --retriever bm25 --top-k 5 "Dùng HTTPException thế nào để trả lỗi 404?"
fastapi-doctutor ask "Làm sao dùng TestClient kiểm tra mã trạng thái của một route?"
fastapi-doctutor --data-dir ./data --ollama-url http://127.0.0.1:11434 index
```

- `search` lists the ranked section IDs, pinned source URLs, and excerpts. It defaults to five results. `search --retriever bm25` reads the cached archive directly and works with Ollama stopped.
- `ask` generates a cited answer and displays separate retrieval and generation timings. It defaults to four passages.
- Both commands accept `--retriever auto|vector|bm25|hybrid` and a positive `--top-k`. Put global options such as `--data-dir` and `--ollama-url` before the subcommand.

## Run Gradio locally

Gradio has three flows. **Tra cứu** (Lookup) uses BM25 to display documentation passages directly. **Bài mẫu** (Sample lessons) shows reviewed code and an exercise for the selected topic. **Hỏi AI** (Ask AI) retrieves evidence and generates an explanation or example. Lookup and lessons are available as soon as the portable corpus loads. They use CPU and remain available when the AI backend is unavailable or busy.

Create a separate virtual environment for Gradio. The `test` extra belongs in the environment used to execute examples against FastAPI `0.128.0`. Gradio resolves its own compatible FastAPI and Starlette versions.

```powershell
python -m venv .venv-gradio
.\.venv-gradio\Scripts\Activate.ps1
python -m pip install -e . 'gradio==6.34.0'
```

On macOS or Linux, use `python3 -m venv .venv-gradio` and `source .venv-gradio/bin/activate`. From the repository root, export the corpus for lookup and lessons. This step uses the pinned documentation archive.

```sh
python -c "from pathlib import Path; from fastapi_doctutor.portable import prepare_corpus; prepare_corpus(Path('data/portable'), Path('data'))"
python -X utf8 gradio_app.py
```

Open [DocTutor in Gradio](http://127.0.0.1:7860), or use the loopback URL printed at startup. To enable **Hỏi AI**, build the Chroma index from the same data directory and launch Gradio with the Ollama backend. Both Ollama models must be available.

```powershell
fastapi-doctutor index
$env:DOCTUTOR_BACKEND = 'ollama'
python -X utf8 gradio_app.py
```

On macOS or Linux, launch with `DOCTUTOR_BACKEND=ollama python -X utf8 gradio_app.py` after building the index. Gradio verifies that the Chroma records match `corpus.json`. Ollama supplies the vectors in this mode. The Transformers and ZeroGPU workflows use a separate portable vector bundle. [Gradio and private ZeroGPU staging](#gradio-and-private-zerogpu-staging)

## Ask about your documents

Install the upload extra in your Gradio environment. Start Ollama with the two models from the quickstart. The FastAPI tab uses its own corpus and index from the Gradio setup above.

```powershell
python -m pip install -e '.[uploads]'
$env:DOCTUTOR_BACKEND = 'ollama'
$env:DOCTUTOR_UPLOADS = '1'
python -X utf8 gradio_app.py
```

On macOS or Linux, launch with `DOCTUTOR_BACKEND=ollama DOCTUTOR_UPLOADS=1 python -X utf8 gradio_app.py`. Open [Gradio on localhost](http://127.0.0.1:7860) and select **Tài liệu của tôi**. Add up to ten files per submission, click **Lập chỉ mục**, then ask a question in Vietnamese. Select a source to read the cited excerpt and its location.

| Format | Supported content | Citation location |
| --- | --- | --- |
| PDF | Pages with a text layer | Page number |
| DOCX | Headings, paragraphs, and simple tables | Heading and table number where applicable |
| HTML / HTM | Static text and simple tables | Heading |
| XLSX | Stored values, including cached results when present | Worksheet and cell range |

The upload limit is 20 MiB per file. The library is intended for a single user on localhost and uses local Ollama endpoints. It stores uploaded bytes, document metadata, and a separate Chroma index under `data/uploads/` by default, or under `uploads/` inside `DOCTUTOR_DATA_DIR`. Keep that directory to reuse the library after restarting. Uploading a file with the same name replaces it after the new version is indexed. To remove a document, select it under **Tệp trong kho** and click **Xóa tệp đã chọn**. PDF OCR and spreadsheet calculations are outside the 0.4 beta scope.

Uploaded-document search uses the Vietnamese question together with English search terms generated locally by Ollama. Spreadsheet excerpts include column labels, units present in the headers, and group headings. To refresh an XLSX indexed by 0.4 beta, upload the same workbook again under its existing filename.

Use `python -X utf8 -m evaluation.uploads_benchmark --output data/v04-uploads-acceptance.json` with the local Ollama servers to evaluate location-aware retrieval, answer correctness, and missing evidence on the sample files. [0.4 beta acceptance report](evaluation/REPORT_V04.md)

### Evaluate on real public documents

The [source manifest](evaluation/real_documents/manifest.json) pins public PDF, DOCX, HTML, and XLSX documents by publisher, license, URL, and SHA-256. The development and acceptance sets split by document family. HTML snapshots contain the article text, with page chrome and media removed. Original attachments and the pinned snapshots stay in an ignored local data directory.

```sh
python -X utf8 -m evaluation.real_documents_benchmark fetch --corpus data/v05-corpus
python -X utf8 -m evaluation.real_documents_benchmark run --corpus data/v05-corpus --split dev --output data/real-dev.json
python -X utf8 -m evaluation.real_documents_benchmark run --corpus data/v05-corpus --split acceptance --output data/real-acceptance.json
```

Run `fetch` only when the pinned files are missing. If a publisher changes a file, the command reports the hash mismatch. Use the pinned local snapshot to repeat the comparison. With separate local Ollama endpoints, add `--gpu-ingestion` to build vectors through the generation endpoint and use the embedding endpoint for queries. Use the same mode for both measurements.

Review each returned answer against the expected facts in the JSONL files, checking the entity, value, unit, and period together. For each answerable case, record `answer_sha256`, a `claims_correct` boolean for each fact in order, and an `unsupported_additions` boolean. The scorer checks the reviewed claims against the actual source locations and evidence fragments. Missing-evidence cases are scored directly from the recorded response.

```sh
python -X utf8 -m evaluation.real_documents_benchmark score --result data/real-acceptance.json --review data/real-acceptance.review.json
```

[Real-document evaluation report](evaluation/REPORT_V05.md)

## How retrieval and generation work

```mermaid
flowchart LR
    A[FastAPI 0.128.0 archive] --> B[Parse sections and expand Python snippets]
    B --> C[(Chroma or portable vector index)]
    B --> D[(Portable corpus)]
    Q[Vietnamese question] --> R[Retrieve source sections]
    C --> R
    D --> R
    D --> L[BM25 lookup and reviewed lessons]
    R --> G[Generate answer with section references]
    G --> V[Check citations and Python requirements]
    V --> O[Vietnamese explanation and pinned source links]
```

1. **Ingest by section.** Each passage keeps its heading, topic, version, stable section ID, and pinned source URL. Embedding uses prose with code fences removed. The complete passage remains available for citations and examples.
2. **Rank the passages.** `vector` uses semantic similarity. `bm25` matches terms and includes code identifiers for code requests. `hybrid` uses reciprocal rank fusion. The default `auto` uses vector search for explanation questions and combines semantic and lexical evidence for code requests, with priority for certain explicit API and decorator requirements. A topic filter narrows the corpus before ranking.
3. **Generate with evidence.** The backend receives the question and selected passages. It returns an explanation, optional Python code, and citation numbers in separate fields. When a requested API is missing from the retrieved evidence, DocTutor can return its insufficient-documentation response.
4. **Check before display.** The app checks citation indices, syntax, undefined names, and supported requirements such as literal route paths, sync or async handlers, and decorator options. It can request one repair for explicitly requested code. An invalid optional example is withheld while the cited explanation is returned. Review generated examples before running them. The evaluation suite separately executes reviewed examples with FastAPI `TestClient`.

## Windows beta through Tailscale Funnel

The verified Windows deployment runs CPU embedding on **`127.0.0.1:11456`**, CUDA generation on **`127.0.0.1:11457`**, and Gradio on **`127.0.0.1:7860`**. The release machine used Python 3.13, Gradio 6.34.0, and a Quadro T2000 with the 4B Q4 model and a 6,144-token generation context. The app handles one active AI request and up to six queued requests. [Windows release evidence](evaluation/REPORT_BETA2.md) · [CPU and CUDA comparison](evaluation/REPORT_CPU_GPU_FUNNEL.md)

### Prepare the verified candidate

Keep the archive, approved SHA-256, release configuration, and test receipts together. Files in `data/` are local to the release host and are ignored by Git.

| Local artifact | SHA-256 |
| --- | --- |
| `data/fastapi-doctutor-beta2-candidate.zip` | `426E4287C9C5D4FA0DA810B8AF8822176B4A10468AA63999E8E3BF8114F20DBF` |
| `data/fastapi-doctutor-cpu-gpu-optional-code-candidate.zip` (previous verified release) | `596993E82FC97FCF566C1095DCC3E4DADF9A096AC342901FC69524D0BCBFE87C` |

The Windows launcher expects its runtime environment at `data/zerogpu-smoke-venv` and its model cache at `data/ollama`. For a fresh release host, verify the archive first, then extract a bootstrap copy to install the locked dependencies and recover the HTTPS probe. Retain the original ZIP for the launcher. Use Python 3.13 with the Windows lockfile.

```powershell
$archive = 'data/fastapi-doctutor-beta2-candidate.zip'
$approvedHash = '426E4287C9C5D4FA0DA810B8AF8822176B4A10468AA63999E8E3BF8114F20DBF'
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $archive).Hash -ne $approvedHash) {
    throw 'The candidate SHA-256 does not match the release record.'
}

python -m zipfile -e $archive data/beta-package-bootstrap
py -3.13 -m venv data/zerogpu-smoke-venv
$betaPython = '.\data\zerogpu-smoke-venv\Scripts\python.exe'
& $betaPython -m pip install -r data/beta-package-bootstrap/requirements-cpu-gpu-win-py313.lock
& $betaPython -m pip install -e . --no-deps
if (!(Test-Path -LiteralPath 'data/cpu-gpu-funnel-probe.py')) {
    Copy-Item -LiteralPath 'data/beta-package-bootstrap/data/cpu-gpu-funnel-probe.py' -Destination 'data/cpu-gpu-funnel-probe.py'
}
```

Populate `data/ollama` once. Start a temporary Ollama server with the cache path in one PowerShell window.

```powershell
$cache = New-Item -ItemType Directory -Path 'data/ollama' -Force
$env:OLLAMA_MODELS = $cache.FullName
$env:OLLAMA_HOST = '127.0.0.1:11456'
ollama serve
```

In another terminal, set `$env:OLLAMA_HOST = 'http://127.0.0.1:11456'` and run the two `ollama pull` commands from the quickstart. Stop the temporary server after both downloads finish so the launcher can bind the port. The ZIP supplies the matching Chroma index and portable corpus. [Ollama model storage and server configuration](https://docs.ollama.com/faq)

### Funnel rehearsal and beta windows

Use a signed-in Tailscale client with MagicDNS, HTTPS certificates, and the `funnel` node attribute enabled for the release host. Funnel publishes the Gradio endpoint on public HTTPS port `8443`. Certificate issuance records the fully qualified hostname in public certificate transparency logs. Use an Administrator PowerShell window if the current session cannot access the Tailscale service. [Funnel prerequisites](https://tailscale.com/docs/features/tailscale-funnel) · [Tailscale HTTPS certificates](https://tailscale.com/docs/how-to/set-up-https-certificates)

Create `data/release.json` with the following fields. Replace the checksum and timestamps with the approved values. Set `browser_check` to `passed` after checking lookup, lessons, and a cited answer in a browser.

```json
{
  "package": "data/fastapi-doctutor-beta2-candidate.zip",
  "package_sha256": "<approved SHA-256>",
  "opens_at": "<ISO 8601 opening timestamp with offset>",
  "closes_at": "<ISO 8601 closing timestamp with offset>",
  "browser_check": "passed"
}
```

Run the launcher from the repository root and allow several minutes for preflight. Use a fresh receipt directory for each run and a separate configuration with future timestamps for the loopback rehearsal.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/windows-beta-window.ps1 -ReleaseConfig data/release.json -VerifyOnly
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/windows-beta-window.ps1 -ReleaseConfig data/rehearsal.json -ReceiptDirectory data/local-rehearsal -LocalOnly
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/windows-beta-window.ps1 -ReleaseConfig data/release.json -ReceiptDirectory data/beta-window
```

- `-VerifyOnly` checks the package SHA-256 and timestamps. `-LocalOnly` exercises the packaged app, preflight, and shutdown over loopback. Use a future window for each run.
- The public run starts both Ollama servers and Gradio, waits for the scheduled opening, and verifies HTTPS through a public relay. Share the URL once `ready.json`, `funnel-open.json`, and `open.json` show successful checks.
- Test the public URL from an independent network where possible. A laptop browser and a phone using cellular data can exercise two concurrent sessions. Check that lookup and lessons respond while AI requests are pending.
- At the scheduled close, check `funnel-closed.json`, `closed.json`, and `finished.json`. For an early stop, create `window.stop` in that run's receipt directory. Use `-ResumeWindow` with a fresh receipt directory if recovering during the approved window. The original closing time still applies.
- If a Windows PowerShell console shows **Select**, press **Esc** to resume output. If a manual Funnel session remains active after stopping the launcher, turn off that mapping and recheck its status. [Funnel command reference](https://tailscale.com/docs/reference/tailscale-cli/funnel)

```powershell
tailscale funnel --https=8443 http://127.0.0.1:7860 off
tailscale funnel status --json
```

### Run the split backend manually

Use this path for local comparisons, diagnostics, or benchmark runs. Start each role in its own PowerShell window. Set `OLLAMA_MODELS` to the same cache path in both windows when using the release cache.

```powershell
# Embedding server
$env:OLLAMA_HOST = '127.0.0.1:11456'
$env:OLLAMA_NO_CLOUD = '1'
$env:OLLAMA_VULKAN = '0'
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:OLLAMA_NUM_PARALLEL = '1'
$env:OLLAMA_MAX_LOADED_MODELS = '1'
ollama serve
```

```powershell
# Generation server
$env:OLLAMA_HOST = '127.0.0.1:11457'
$env:OLLAMA_NO_CLOUD = '1'
$env:OLLAMA_VULKAN = '0'
$env:CUDA_VISIBLE_DEVICES = '0'
$env:OLLAMA_LLM_LIBRARY = 'cuda_v12'
$env:OLLAMA_NUM_PARALLEL = '1'
$env:OLLAMA_MAX_LOADED_MODELS = '1'
ollama serve
```

From the extracted candidate root, activate the separate Gradio environment and select the packaged artifacts and both endpoints. These settings also apply to `evaluation.benchmark --app-backend ollama`. If rebuilding Chroma, set `OLLAMA_HOST` to the embedding endpoint before running `index`.

```powershell
$env:DOCTUTOR_BACKEND = 'ollama'
$env:DOCTUTOR_OLLAMA_EMBED_URL = 'http://127.0.0.1:11456'
$env:DOCTUTOR_OLLAMA_GENERATE_URL = 'http://127.0.0.1:11457'
$env:DOCTUTOR_DATA_DIR = (Resolve-Path 'data/beta-ollama').Path
$env:DOCTUTOR_PORTABLE_DIR = (Resolve-Path 'data/portable').Path
python -X utf8 gradio_app.py
```

Warm up with one cited question and use `ollama ps` against each address to check CPU and GPU placement. For manual publication after loopback acceptance, run `tailscale funnel --https=8443 http://127.0.0.1:7860` in the foreground and verify the reported HTTPS URL from another network. At close, stop the foreground command and run the shutdown checks above.

### Rollback and CPU fallback

1. Close the current Funnel mapping and confirm the previous HTTPS endpoint has stopped responding.
2. Select the last verified archive and compare its SHA-256 with the release record. Keep its application, corpus, index, and model tags together.
3. Run the restored release on loopback and confirm a lookup plus a cited AI answer. Use a fresh release configuration and receipt directory for the next scheduled window.

The CPU fallback uses a single Ollama server for both models. For the historical CPU candidate archive, use Python 3.13 with its `requirements-cpu-win-py313.lock` and install the extracted project with `python -m pip install -e . --no-deps`. Run the server in a fresh PowerShell window.

```powershell
$env:OLLAMA_HOST = '127.0.0.1:11437'
$env:OLLAMA_NO_CLOUD = '1'
$env:OLLAMA_VULKAN = '0'
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:OLLAMA_NUM_PARALLEL = '1'
ollama serve
```

In the Gradio terminal, use the matching data and corpus paths from the restored candidate. Check placement with `ollama ps` and verify latency before publication. [CPU release report](evaluation/REPORT_CPU_FUNNEL.md)

```powershell
$env:OLLAMA_HOST = 'http://127.0.0.1:11437'
Remove-Item Env:DOCTUTOR_OLLAMA_EMBED_URL, Env:DOCTUTOR_OLLAMA_GENERATE_URL -ErrorAction SilentlyContinue
$env:DOCTUTOR_BACKEND = 'ollama'
$env:DOCTUTOR_DATA_DIR = (Resolve-Path 'data/beta-ollama').Path
$env:DOCTUTOR_PORTABLE_DIR = (Resolve-Path 'data/portable').Path
python -X utf8 gradio_app.py
```

## Gradio and private ZeroGPU staging

Use a separate Python 3.12 environment for the `space` extra. The portable build writes `corpus.json` and `vectors.npz` with checksums and pinned encoder settings. Use `--cache-dir` to select a checkpoint cache, or `--offline` when the required files are already cached.

```sh
python -m pip install -e '.[space]'
python -m fastapi_doctutor.portable --data-dir data --output data/portable
python -m space.prepare --index data/portable --output data/space-beta
```

To try both pinned Transformers checkpoints locally, set `DOCTUTOR_TRANSFORMERS_DEVICE` to `cpu` or `cuda` before running `python gradio_app.py`. To stage ZeroGPU, upload the prepared payload to a private Gradio Space with ZeroGPU enabled. The payload includes the app, corpus, vectors, dependencies, model revisions, and FastAPI documentation license. For remote vector building, prepare a temporary payload with `space.prepare --encoder-only` and export its vectors and matching corpus before preparing the full payload. [Space configuration](space/README.md) · [ZeroGPU eligibility and quotas](https://huggingface.co/docs/hub/spaces-zerogpu)

Enable `DOCTUTOR_ENABLE_EVALUATION=1` on private staging when running the remote benchmark. Authenticate to Hugging Face before calling the private Space. Keep benchmark endpoints disabled in public deployments.

```sh
python -m evaluation.benchmark --dataset evaluation/acceptance_v02.jsonl --portable-dir data/portable --compare-core --space OWNER/PRIVATE-SPACE --output data/beta-regression.json --answers --code-only
python -m evaluation.benchmark --dataset evaluation/acceptance_v03.jsonl --portable-dir data/portable --space OWNER/PRIVATE-SPACE --output data/beta-acceptance.json --answers
```

If a quota interruption stops generation, use `--resume` with the same Space revision, result file, dataset, index, profile, retrieval strategy, and answer mode. When rolling staging back, restore the last verified Space revision and check lookup plus a cited response. [ZeroGPU evaluation report](evaluation/REPORT_V03.md)

## Configuration and troubleshooting

| Setting | Default | Effect |
| --- | --- | --- |
| `OLLAMA_HOST` | `http://127.0.0.1:11434` | Shared Ollama address. `--ollama-url` overrides it for CLI and benchmark calls. |
| `DOCTUTOR_DATA_DIR` | `data/` | Location of the FastAPI archive and Chroma index. Use the same directory for indexing and querying. |
| `DOCTUTOR_PORTABLE_DIR` | `data/portable/` | Gradio corpus or portable vector bundle. Pass the matching directory with `--portable-dir` for app-backend benchmarks. |
| `DOCTUTOR_BACKEND` | Unset for local Gradio | Set to `ollama` for local AI. With no local backend configured, Gradio serves lookup and lessons. |
| `DOCTUTOR_OLLAMA_EMBED_URL` | Shared Ollama endpoint | Separate embedding endpoint for Gradio and its Ollama benchmark profile. |
| `DOCTUTOR_OLLAMA_GENERATE_URL` | Shared Ollama endpoint | Separate generation and repair endpoint for Gradio and its Ollama benchmark profile. |
| `DOCTUTOR_TRANSFORMERS_DEVICE` | Unset | Load both local Transformers checkpoints on `cpu` or `cuda`. |
| `DOCTUTOR_EVAL_RESULTS` | `evaluation/results.json` | Select the saved answer file for `evaluation/test_examples.py`. |
| `LANGSMITH_TRACING` | Inherited | The PowerShell example sets it to `false` for local development. |

Load the sample values in PowerShell with `. .\config.example.ps1`. [Sample configuration](config.example.ps1)

- **Ollama cannot connect.** Check that the server is running at the configured address and that `ollama list` shows both model tags there. For split hosting, check each port separately.
- **Index missing or outdated.** Run `fastapi-doctutor index` with the app's data directory and embedding endpoint. If Gradio reports a mismatch between Chroma and the portable corpus, rebuild both from the same pinned archive.
- **Lookup or lessons are unavailable.** Check that Gradio can read `corpus.json` under `DOCTUTOR_PORTABLE_DIR`. For the Ollama backend, the corpus can be exported without building Transformers vectors.
- **AI is busy or unavailable.** Check the configured generation endpoint and confirm the model with `ollama ps`. Use Gradio lookup and sample lessons while generation recovers.
- **The launcher misses the opening time.** Read the preflight logs in the receipt directory. Resume only within the approved interval, or create a release configuration for a new window.

## Tests and evaluation

### Application tests

Install `.[test]` in the main environment and run the application suite.

```sh
python -m pytest
```

The default suite uses local fixtures and covers corpus parsing, index compatibility, retrieval, grounded answers, code validation, Streamlit, and reviewed lesson behavior. Run Gradio tests in the separate Gradio environment.

```sh
python -m pip install -e '.[uploads]' pytest
python -m pytest -q tests/test_gradio_app.py tests/test_uploads.py
```

GitHub Actions runs the core suite on Windows and Linux and exercises Gradio in a separate Linux job. [CI workflow](.github/workflows/tests.yml)

### Compare retrieval and regenerate answers

Keep development questions separate from the held-out datasets. The benchmark compares four retrievers using **Hit@5**, the share of questions with an accepted section in the first five results, and **MRR@5**, which rewards an earlier match. Output files record per-question rankings, source IDs, model information, and the dataset checksum.

Use the local Ollama index for a development run.

```sh
python -X utf8 -m evaluation.benchmark --dataset evaluation/dev_v03.jsonl --output data/dev-v03-rerun.json
```

To reproduce the Windows beta profile, use the same [endpoints and data settings](#run-the-split-backend-manually) as Gradio. Run the benchmarks from a checkout or candidate root that includes the evaluation datasets.

```sh
python -X utf8 -m evaluation.benchmark --dataset evaluation/acceptance_v02.jsonl --app-backend ollama --portable-dir data/portable --answers --code-only --output data/beta-v02-examples.json
python -X utf8 -m evaluation.benchmark --dataset evaluation/acceptance_v02.jsonl --app-backend ollama --portable-dir data/portable --profile core --answers --output data/beta-v02-core.json
python -X utf8 -m evaluation.benchmark --dataset evaluation/acceptance_v03.jsonl --app-backend ollama --portable-dir data/portable --answers --output data/beta-v03-acceptance.json
```

`--answers` generates answers for code and out-of-scope cases. Add `--code-only` to limit generation to cases with Python checks. `--strategy` selects the retriever used for answer generation. The benchmark still compares all four rankings. Use the ten-topic profile for v0.3 and the six-topic `core` profile to score the v0.2 out-of-scope cases. CORS is among the indexed topics in the beta profile.

### Recheck reviewed Python examples

Use the `.[test]` environment to run reviewed examples with FastAPI `0.128.0`. The test suite extracts the first Python fenced block from each selected answer, requires its SHA-256 to match the review file, and checks the case's HTTP contract with `TestClient`.

```powershell
$env:DOCTUTOR_EVAL_RESULTS = (Resolve-Path 'evaluation/v02_results.json').Path
python -m pytest -q evaluation/test_examples.py
Remove-Item Env:DOCTUTOR_EVAL_RESULTS
```

Review new model output before creating its companion `*.reviewed_examples.json`. This command reports the recorded failure for `c31` because that answer withheld its example. The saved historical baseline in `evaluation/results.json` includes earlier failures. [Review file example](evaluation/v02_results.reviewed_examples.json) · [v0.2 results and case notes](evaluation/REPORT_V02.md)

### Measure browser-facing latency

Use the separate Gradio environment and a running Gradio server. The smoke test submits two AI requests per round and checks lookup while requests are pending. It records warm-up separately, along with response time, queue observations, and timeouts.

```sh
python -X utf8 -m evaluation.funnel_smoke --url http://127.0.0.1:7860 --rounds 10 --output data/local-latency.json
python -X utf8 -m evaluation.funnel_smoke --url https://MACHINE.TAILNET.ts.net:8443 --rounds 10 --output data/https-latency.json
```

Run the HTTPS command during an active test window. Use a client on a separate network when measuring the external user path. Record the client location, sample counts, and timeouts with the p95 figures.

### Recorded results

The verified Windows beta candidate reached the following results using `auto` for release scoring.

| Dataset and profile | Hit@5 | Examples with supporting sources and passing HTTP checks | Insufficient-evidence responses |
| --- | ---: | ---: | ---: |
| v0.2 questions on the beta profile, with scope checks on the historical core profile | 39/40 | 9/10 | 10/10 |
| v0.3 beta profile | 20/20 | 4/4 | 10/10 |

The release targets were 36/40 retrieval hits and 9/10 examples for v0.2, 18/20 hits and 4/4 examples for v0.3, and 10/10 insufficient-evidence responses for the applicable profile.

The HTTPS rehearsal recorded **20/20 sourced AI answers** with **zero timeouts**. Warm lookup p95 was **1.138 seconds** against a 2-second target. AI p95 was **48.325 seconds** against a 60-second target. The clients ran on the release host through a public relay.

The follow-up run with a laptop and an OPPO Reno5 on cellular data passed **9/9 checks**, including two pairs of near-simultaneous AI requests and a lesson opened while AI was pending. This was a scripted browser run. Independent tester feedback remains an open item. [Beta handoff and evidence](evaluation/REPORT_BETA2.md) · [v0.1 baseline](evaluation/REPORT.md) · [V2 retrieval and grounding results](evaluation/REPORT_V2.md)

## Repository layout

```text
app.py                       Streamlit entry point
gradio_app.py                Gradio entry point
src/fastapi_doctutor/
  cli.py                     Index, search, and ask commands
  corpus.py                  Versioned archive loading and section parsing
  retrieval.py               Vector, BM25, hybrid, and auto ranking
  rag.py                     Chroma persistence, answer generation, and citations
  question.py                Question and example requirement detection
  code_validation.py         Static validation of generated Python
  portable.py                JSON corpus and portable vector bundle
  runtime.py                 Shared lookup, lessons, retrieval, and generation for Gradio
  transformers_backend.py    Pinned local Transformers checkpoints
scripts/                     Windows beta launcher
space/                       Private Gradio Space configuration and payload builder
tests/                       Application tests and fixtures
evaluation/                  Datasets, benchmark tools, reviewed examples, and reports
data/                        Local downloads, indexes, candidate archives, and receipts
```

The documentation bundle preserves the upstream FastAPI license as `FASTAPI-LICENSE`. For contribution conventions, evaluation requirements, and pull request expectations, see the [repository guidelines](AGENTS.md).
