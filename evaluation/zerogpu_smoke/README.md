---
title: FastAPI DocTutor ZeroGPU smoke
sdk: gradio
sdk_version: '6.34.0'
python_version: '3.12.12'
app_file: app.py
preload_from_hub:
  - Qwen/Qwen3-Embedding-0.6B config.json,model.safetensors,tokenizer.json,tokenizer_config.json 97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3
  - Qwen/Qwen3-4B-Instruct-2507 config.json,generation_config.json,model.safetensors.index.json,model-00001-of-00003.safetensors,model-00002-of-00003.safetensors,model-00003-of-00003.safetensors,tokenizer.json,tokenizer_config.json cdbee75f17c01a7cc42f958dc650907174af0554
---

# ZeroGPU smoke test

This Gradio probe uses two development questions and the pinned FastAPI 0.128.0 corpus. CPU lookup uses BM25 independently of the GPU queue. A single GPU call embeds the query and shortlisted passages, generates an answer, and validates its citations and Python syntax. It reports model startup and per-request timings. The probe does not execute generated Python.

Hugging Face installs the ZeroGPU-compatible `spaces` package as part of the Space build. The probe uses the runtime package selected by the platform.

From the repository root, with the project installed and the FastAPI archive already cached, prepare the upload in `data/zerogpu-smoke/`:

```powershell
python -m evaluation.zerogpu_smoke.prepare
```

Use a private Gradio Space with ZeroGPU hardware to run the probe. Try both development cases and the simulated GPU failure, then rerun CPU lookup during a GPU request. For the smoke to pass, the explanation must cite a supporting section, the code response must also pass the existing static checks, and CPU lookup must retain its sources when the GPU is unavailable. A private Space cannot exercise the public anonymous visitor path.

With `gradio_client` and `huggingface_hub` installed, run this from the repository root after the Space reaches **Running**. The verifier uses the active local Hugging Face login and writes the output to `data/zerogpu-smoke-result.json` for review.

```powershell
python -m evaluation.zerogpu_smoke.verify YOUR_ACCOUNT/YOUR_PRIVATE_SPACE
```

## Private Space smoke results

Space revision `a8b3719a1bb61c6703a7a011a3eaed506e61823f` reached `RUNNING` on `zero-a10g` using a verified free personal account. Both development questions cited their expected FastAPI `0.128.0` section in two concurrent Gradio sessions. The generated `GET /magazines` example also passed both HTTP checks against FastAPI `0.128.0` after review.

| Observation | Time |
| --- | ---: |
| Application initialization, including loading both models | 10.25 s |
| Explanation request, end to end | 11.19 s |
| Code request, end to end | 10.87 s |
| GPU execution, explanation and code | 3.23 s and 3.70 s |
| Warm direct CPU lookup, four HTTP samples | 0.27–0.77 s |

The CPU lookup returned pinned sources while the two AI requests were running and after a simulated GPU failure. The first generated code answer included an unsupported explanation of a FastAPI option. The rerun after tightening the prompt described the requested behavior and returned the same reviewed code. These are smoke samples on the six-topic corpus. The owner chose private staging and authenticated acceptance. Public anonymous quota behavior is outside this verification.
