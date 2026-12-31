"""Gradio beta entry point for ZeroGPU and local hosting."""

import logging
import os
from pathlib import Path
from time import perf_counter

import gradio as gr
import httpx

from fastapi_doctutor.corpus import CORE_TOPICS, FASTAPI_VERSION, TOPIC_LABELS, TOPICS
from fastapi_doctutor.lessons import LESSONS
from fastapi_doctutor.portable import PortableStore
from fastapi_doctutor.question import retrieval_query
from fastapi_doctutor.rag import PYTHON_EXAMPLE
from fastapi_doctutor.retrieval import STRATEGIES, Retrieval
from fastapi_doctutor.runtime import AI_TIMEOUT, AI_UNAVAILABLE, CORPUS_UNAVAILABLE, DocTutor, ollama_urls, question_text

LOGGER = logging.getLogger(__name__)
DEFAULT_DIRECTORY = Path(__file__).resolve().parent / "data" / "portable"


def create_app(tutor: DocTutor, gpu=None, *, evaluate: bool = False) -> gr.Blocks:
    def ask_model(question: str, topic: str) -> dict:
        return tutor.ask(question, topic)

    def evaluate_model(question: str, profile: str, strategy: str) -> dict:
        question = question_text(question)
        if profile not in ("core", "beta") or strategy not in STRATEGIES:
            raise ValueError("Cấu hình nghiệm thu không hợp lệ.")
        started = perf_counter()
        rankings = tutor.retrieve(question, "all", strategy="compare", core=profile == "core")
        retrieval_seconds = round(perf_counter() - started, 4)
        return {
            "rankings": {name: [doc.metadata["section_id"] for doc in docs] for name, docs in rankings.items()},
            "retrieval_seconds": retrieval_seconds,
            "generation": tutor.generate(question, rankings[strategy]),
        }

    def rank_batch(questions: list[str], profiles: list[str]) -> dict:
        if not 1 <= len(questions) <= 24 or not profiles or any(key not in ("core", "beta") for key in profiles):
            raise ValueError("Chọn 1–24 câu hỏi và cấu hình nghiệm thu hợp lệ.")
        questions = [question_text(question) for question in questions]
        focused = list(dict.fromkeys(retrieval_query(question) for question in questions))
        embeddings = tutor.encoder.queries(focused)
        query_vectors = dict(zip(focused, embeddings, strict=True))
        results = {}
        for profile in profiles:
            retriever = Retrieval(PortableStore(
                tutor.documents, vectors=tutor.matrix, embed_query=query_vectors.__getitem__,
                topics=CORE_TOPICS if profile == "core" else None,
            ))
            results[profile] = [
                {method: [doc.metadata["section_id"] for doc in docs] for method, docs in retriever.compare(question, 5).items()}
                for question in questions
            ]
        return results

    ai_job = gpu(duration=40)(ask_model) if gpu else ask_model
    evaluation_job = gpu(duration=45)(evaluate_model) if evaluate and gpu else evaluate_model
    ranking_job = gpu(duration=10)(rank_batch) if evaluate and gpu else rank_batch

    def ask(question: str, topic: str) -> tuple[str, str, str]:
        if tutor.corpus_error:
            return CORPUS_UNAVAILABLE, "", ""
        try:
            question = question_text(question)
            if topic not in tutor.lookup_indexes:
                raise ValueError("Chọn một chủ đề hợp lệ.")
        except ValueError as exc:
            return str(exc), "", ""
        if not tutor.ai_available:
            return AI_UNAVAILABLE, "", ""
        started = perf_counter()
        try:
            result = ai_job(question, topic)
        except (TimeoutError, httpx.TimeoutException):
            LOGGER.warning("ask_timeout seconds=%.3f", perf_counter() - started)
            return AI_TIMEOUT, "", ""
        except Exception as exc:
            LOGGER.warning("ask_failed kind=%s seconds=%.3f", type(exc).__name__, perf_counter() - started)
            return AI_UNAVAILABLE, "", ""
        LOGGER.info("ask_completed retrieval=%.3f generation=%.3f", result["retrieval_seconds"], result["seconds"])
        answer = result["answer"]
        sample = PYTHON_EXAMPLE.search(answer)
        links = "\n\n".join(
            f"[{item['number']}. {tutor.sections[item['section_id']].metadata['title']}]({item['url']})"
            for item in result["citations"]
        )
        return (answer[:sample.start()].rstrip(), sample["code"].strip(), links) if sample else (answer, "", links)

    choices = [(TOPIC_LABELS[key], key) for key in ("all", *TOPICS) if key in tutor.lookup_indexes]
    lessons = [(TOPIC_LABELS[key], key) for key in TOPICS if LESSONS[key].source in tutor.sections]
    first_lesson = lessons[0][1] if lessons else None
    instructions, starter_code = tutor.lesson(first_lesson) if first_lesson else (CORPUS_UNAVAILABLE, "")
    with gr.Blocks(title="FastAPI DocTutor", analytics_enabled=False) as app:
        gr.Markdown(f"# FastAPI DocTutor\nHọc FastAPI bằng tiếng Việt · Tài liệu `{FASTAPI_VERSION}` · {len(tutor.topics)} chủ đề")
        with gr.Row():
            question = gr.Textbox(label="Câu hỏi", placeholder="Làm sao kiểm thử một route bằng TestClient?", scale=3)
            topic = gr.Dropdown(choices, value="all", label="Chủ đề", scale=1)
        with gr.Row():
            request = gr.Button("Hỏi AI", variant="primary")
            search = gr.Button("Tra cứu tài liệu")
        with gr.Row():
            with gr.Column(scale=1):
                gr.Markdown("## Trả lời")
                explanation = gr.Markdown(CORPUS_UNAVAILABLE if tutor.corpus_error else "Bạn có thể hỏi AI hoặc đọc tài liệu trước.")
                code = gr.Code(language="python", label="Ví dụ Python")
                citations = gr.Markdown()
            with gr.Column(scale=1):
                with gr.Tab("Tra cứu"):
                    excerpts = gr.Markdown("Kết quả tra cứu và liên kết tới tài liệu chính thức sẽ xuất hiện ở đây.")
                with gr.Tab("Bài mẫu"):
                    sample_topic = gr.Dropdown(lessons, value=first_lesson, label="Chủ đề bài mẫu")
                    practice = gr.Markdown(instructions)
                    sample_code = gr.Code(starter_code, language="python", label="Mã bài mẫu")
        search.click(tutor.lookup, [question, topic], excerpts, queue=False, api_name="lookup")
        if lessons:
            sample_topic.change(tutor.lesson, sample_topic, [practice, sample_code], queue=False, api_name="lesson")
        request.click(
            tutor.lookup, [question, topic], excerpts, queue=False, api_visibility="private",
        ).success(
            ask, [question, topic], [explanation, code, citations],
            api_name="ask", concurrency_id="model", concurrency_limit=1,
        )
        if evaluate:
            with gr.Column(visible=False):
                profile = gr.Textbox(value="beta")
                strategy = gr.Textbox(value="auto")
                payload = gr.JSON()
                run = gr.Button("Nghiệm thu")
                questions = gr.JSON()
                profiles = gr.JSON()
                rank = gr.Button("So sánh")
            run.click(evaluation_job, [question, profile, strategy], payload, api_name="evaluate", concurrency_id="model")
            rank.click(ranking_job, [questions, profiles], payload, api_name="rank_batch", concurrency_id="model")
    return app.queue(max_size=6, api_open=False)


def main() -> None:
    logging.basicConfig(level=logging.WARNING)
    LOGGER.setLevel(logging.INFO)
    portable_dir = Path(os.getenv("DOCTUTOR_PORTABLE_DIR") or DEFAULT_DIRECTORY)
    data_dir = Path(os.getenv("DOCTUTOR_DATA_DIR") or "data")
    on_space = bool(os.getenv("SPACE_ID"))
    tutor = DocTutor(portable_dir)
    gpu = None
    if on_space and os.getenv("DOCTUTOR_CPU_ONLY") != "1":
        try:
            import spaces

            tutor.load_models("cuda")
            gpu = spaces.GPU
            LOGGER.info("ZeroGPU models and portable index are ready.")
        except Exception as exc:
            LOGGER.warning("AI startup failed: %s", type(exc).__name__)
    elif os.getenv("DOCTUTOR_BACKEND") == "ollama" or os.getenv("DOCTUTOR_OLLAMA_CPU") == "1":
        try:
            tutor.load_ollama(data_dir, *ollama_urls())
            LOGGER.info("Ollama and the local index are ready.")
        except Exception as exc:
            LOGGER.warning("AI startup failed: %s", type(exc).__name__)
    elif device := os.getenv("DOCTUTOR_TRANSFORMERS_DEVICE"):
        try:
            tutor.load_models(device)
        except Exception as exc:
            LOGGER.warning("AI startup failed: %s", type(exc).__name__)
    app = create_app(tutor, gpu, evaluate=bool(gpu) and os.getenv("DOCTUTOR_ENABLE_EVALUATION") == "1")
    app.launch(
        server_name=None if on_space else "127.0.0.1",
        share=False,
        enable_monitoring=False,
        blocked_paths=[str(path.resolve()) for path in (DEFAULT_DIRECTORY.parent, portable_dir, data_dir)],
        theme=gr.themes.Soft(primary_hue="teal", neutral_hue="slate"),
    )


if __name__ == "__main__":
    main()
