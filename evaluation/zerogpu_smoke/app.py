"""Run two grounded FastAPI development cases on a private ZeroGPU Space."""

import os
from pathlib import Path
from time import perf_counter

STARTUP = perf_counter()

import gradio as gr

from fastapi_doctutor.question import asks_for_code, example_requirements, retrieval_query
from smoke import SmokeCorpus, source_links, validate_answer

CORPUS = SmokeCorpus(Path(__file__).with_name("corpus.json"))
EMBEDDING_MODEL = "Qwen/Qwen3-Embedding-0.6B"
EMBEDDING_REVISION = "97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3"
CHAT_MODEL = "Qwen/Qwen3-4B-Instruct-2507"
CHAT_REVISION = "cdbee75f17c01a7cc42f958dc650907174af0554"
SYSTEM_PROMPT = (
    'Trả lời bằng tiếng Việt. Viết tối đa hai câu giải thích, tập trung vào hành vi được hỏi. '
    'Mỗi nhận định phải có nguồn hỗ trợ trực tiếp. Bỏ các tùy chọn FastAPI ngoài yêu cầu. '
    'Chỉ trả về JSON với ba trường: '
    '"answer" (giải thích), "code" (mã Python thuần hoặc chuỗi rỗng), và "citations" '
    '(danh sách số thứ tự nguồn hỗ trợ câu trả lời).'
)


def infer(case_id: str) -> tuple[str, str, str, dict]:
    started = perf_counter()
    torch.cuda.reset_peak_memory_stats()
    picked = CORPUS.search(case_id)
    case = CORPUS.cases[case_id]
    question = case["question"]
    query = f"Instruct: Retrieve relevant FastAPI documentation for a Vietnamese question.\nQuery: {retrieval_query(question)}"

    with torch.inference_mode():
        batch = embedding_tokenizer(
            [query, *(row["text"] for row in picked)],
            padding=True,
            truncation=True,
            max_length=1024,
            return_tensors="pt",
        ).to("cuda")
        embeddings = embedder(**batch).last_hidden_state[:, -1].float()
        embeddings = torch.nn.functional.normalize(embeddings, dim=1)
        order = (embeddings[1:] @ embeddings[0]).argsort(descending=True).tolist()
        passages = [picked[i] for i in order[:4]]
        context = "\n\n".join(f"[Nguồn {i}]\n{row['text']}" for i, row in enumerate(passages, 1))
        requirements = example_requirements(question) if asks_for_code(question) else ""
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"{question}\n\n{requirements}\n\n{context}"},
        ]
        for attempt in range(2):
            tokens = chat_tokenizer.apply_chat_template(
                messages, tokenize=True, add_generation_prompt=True, return_dict=True, return_tensors="pt"
            ).to("cuda")
            output = generator.generate(**tokens, max_new_tokens=384, do_sample=False)
            raw = chat_tokenizer.decode(output[0, tokens.input_ids.shape[-1]:], skip_special_tokens=True)
            try:
                explanation, code, citations = validate_answer(raw, question, passages)
            except ValueError as exc:
                if attempt == 1:
                    raise
                messages += [
                    {"role": "assistant", "content": raw},
                    {"role": "user", "content": f"Sửa và trả lại toàn bộ JSON. {exc}"},
                ]
            else:
                torch.cuda.synchronize()
                cited_ids = [row["section_id"] for row in citations]
                return explanation, code, source_links(citations), {
                    "case": case_id,
                    "gpu_seconds": round(perf_counter() - started, 3),
                    "peak_gpu_mib": round(torch.cuda.max_memory_allocated() / 1024**2),
                    "context_ids": [row["section_id"] for row in passages],
                    "cited_ids": cited_ids,
                    "expected_source_cited": bool(set(cited_ids) & set(case["expected_section_ids"])),
                    "used_repair": bool(attempt),
                }

    raise RuntimeError("Answer validation did not complete.")


MODEL_ERROR = None
try:
    if os.environ.get("DOCTUTOR_SMOKE_DISABLE_AI") == "1":
        raise RuntimeError("GPU disabled for CPU-only verification")
    import spaces
    import torch
    from transformers import AutoModel, AutoModelForCausalLM, AutoTokenizer

    embedding_tokenizer = AutoTokenizer.from_pretrained(
        EMBEDDING_MODEL, revision=EMBEDDING_REVISION, padding_side="left"
    )
    embedder = AutoModel.from_pretrained(
        EMBEDDING_MODEL, revision=EMBEDDING_REVISION, dtype=torch.bfloat16
    ).to("cuda").eval()
    chat_tokenizer = AutoTokenizer.from_pretrained(CHAT_MODEL, revision=CHAT_REVISION)
    generator = AutoModelForCausalLM.from_pretrained(
        CHAT_MODEL, revision=CHAT_REVISION, dtype=torch.bfloat16
    ).to("cuda").eval()
    infer = spaces.GPU(duration=45)(infer)
except Exception as exc:
    MODEL_ERROR = type(exc).__name__
    print(f"ZeroGPU model startup failed: {MODEL_ERROR}: {exc}", flush=True)

STARTUP_SECONDS = round(perf_counter() - STARTUP, 3)
print(f"Smoke app initialized in {STARTUP_SECONDS}s; AI ready={MODEL_ERROR is None}", flush=True)


def lookup(case_id: str) -> tuple[str, str, dict]:
    started = perf_counter()
    passages = CORPUS.search(case_id, limit=5)
    excerpts = "\n\n".join(f"### {row['title']}\n\n{row['text']}" for row in passages)
    return excerpts, source_links(passages), {
        "lookup_seconds": round(perf_counter() - started, 4),
        "section_ids": [row["section_id"] for row in passages],
        "startup_seconds": STARTUP_SECONDS,
    }


def ask(case_id: str, simulate_unavailable: bool) -> tuple[str, str, str, dict]:
    if simulate_unavailable or MODEL_ERROR:
        return "GPU không khả dụng. Bạn vẫn có thể tra cứu tài liệu.", "", "", {
            "status": "fallback", "reason": "simulated" if simulate_unavailable else MODEL_ERROR,
        }
    started = perf_counter()
    try:
        answer, code, sources, metrics = infer(case_id)
    except Exception as exc:
        print(f"ZeroGPU request failed for {case_id}: {type(exc).__name__}: {exc}", flush=True)
        return "Chưa nhận được câu trả lời AI hợp lệ. Bạn vẫn có thể tra cứu tài liệu.", "", "", {
            "status": "fallback", "reason": type(exc).__name__,
            "server_seconds": round(perf_counter() - started, 3),
        }
    metrics["status"] = "ok"
    metrics["server_seconds"] = round(perf_counter() - started, 3)
    metrics["gpu_setup_and_wait_seconds"] = round(metrics["server_seconds"] - metrics["gpu_seconds"], 3)
    return answer, code, sources, metrics


with gr.Blocks(title="FastAPI DocTutor · ZeroGPU") as demo:
    gr.Markdown("# Kiểm thử ZeroGPU\nTài liệu FastAPI `0.128.0`")
    case_id = gr.Dropdown(
        [(case["question"], key) for key, case in CORPUS.cases.items()], value="d01", label="Câu hỏi thử"
    )
    simulate = gr.Checkbox(label="Mô phỏng GPU không khả dụng")
    with gr.Row():
        lookup_button = gr.Button("Tra cứu tài liệu")
        ask_button = gr.Button("Hỏi AI", variant="primary")
    with gr.Tab("Tra cứu"):
        excerpts = gr.Markdown()
        lookup_sources = gr.Markdown()
        lookup_metrics = gr.JSON(label="Số đo tra cứu")
    with gr.Tab("Hỏi đáp AI"):
        answer = gr.Markdown()
        code = gr.Code(language="python", label="Ví dụ Python")
        answer_sources = gr.Markdown()
        metrics = gr.JSON(label="Số đo AI")
    lookup_button.click(lookup, case_id, [excerpts, lookup_sources, lookup_metrics], queue=False, api_name="lookup")
    ask_button.click(ask, [case_id, simulate], [answer, code, answer_sources, metrics], api_name="ask")


if __name__ == "__main__":
    demo.queue(max_size=4, api_open=False).launch()
