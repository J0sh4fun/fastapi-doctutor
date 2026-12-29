"""Gradio beta entry point for Hugging Face ZeroGPU and local testing."""

import logging
import os
from pathlib import Path
from time import perf_counter

import gradio as gr
from langchain_core.documents import Document

from fastapi_doctutor.corpus import CORE_TOPICS, FASTAPI_VERSION, TOPIC_LABELS, TOPICS
from fastapi_doctutor.lessons import LESSONS
from fastapi_doctutor.portable import PortableStore, read_corpus, read_vectors
from fastapi_doctutor.question import retrieval_query
from fastapi_doctutor.rag import INSUFFICIENT_EVIDENCE, PYTHON_EXAMPLE, cited_passages, generate_answer
from fastapi_doctutor.retrieval import ANSWER_TOP_K, STRATEGIES, Retrieval
from fastapi_doctutor.transformers_backend import QwenChat, QwenEncoder

LOGGER = logging.getLogger(__name__)
QUESTION_LIMIT = 800
CONTEXT_CHAR_LIMIT = 12_000
LOOKUP_EMPTY = "Chưa tìm được mục tài liệu phù hợp với câu hỏi này."
AI_UNAVAILABLE = "AI đang không khả dụng. Bạn vẫn có thể đọc kết quả trong mục Tra cứu."
DEFAULT_DIRECTORY = Path(__file__).resolve().parent / "data" / "portable"


def question_text(question: str) -> str:
    question = question.strip()
    if not question or len(question) > QUESTION_LIMIT:
        raise ValueError(f"Nhập câu hỏi từ 1 đến {QUESTION_LIMIT} ký tự.")
    return question


def source_list(sections: list[tuple[int, Document]]) -> list[dict]:
    return [
        {"number": number, "section_id": doc.metadata["section_id"], "url": doc.metadata["source_url"]}
        for number, doc in sections
    ]


def answer_context(ranking: list[Document]) -> list[Document]:
    context = []
    remaining = CONTEXT_CHAR_LIMIT
    for section in ranking[:ANSWER_TOP_K]:
        if len(section.page_content) > remaining:
            break
        context.append(section)
        remaining -= len(section.page_content)
    return context


class DocTutor:
    def __init__(self, directory: Path):
        self.documents, digest = read_corpus(directory)
        self.topics = sorted({doc.metadata["topic"] for doc in self.documents})
        corpus_store = PortableStore(self.documents)
        self.lookup_indexes = {
            key: Retrieval(corpus_store, topic=None if key == "all" else key)
            for key in ("all", *self.topics)
        }
        self.sections = {doc.metadata["section_id"]: doc for doc in self.documents}
        self.encoder = self.chat = self.matrix = None
        self.vector_error = None
        try:
            self.matrix, self.manifest = read_vectors(directory, self.documents, digest)
        except (OSError, KeyError, ValueError) as exc:
            self.vector_error = type(exc).__name__
            self.manifest = None
            LOGGER.warning("Portable index unavailable: %s", self.vector_error)

    def load_models(self, device: str) -> None:
        if self.matrix is None:
            raise RuntimeError("The portable index is unavailable.")
        encoder, chat = QwenEncoder(device), QwenChat(device)
        self.encoder, self.chat = encoder, chat

    def lookup(self, question: str, topic: str) -> str:
        try:
            question = question_text(question)
            retriever = self.lookup_indexes[topic]
        except (KeyError, ValueError):
            return f"Nhập câu hỏi từ 1 đến {QUESTION_LIMIT} ký tự và chọn một chủ đề hợp lệ."
        sections = retriever.search(question, strategy="bm25", k=5)
        return "\n\n".join(
            f"### [{doc.metadata['title']}]({doc.metadata['source_url']})\n\n{doc.page_content}"
            for doc in sections
        ) or LOOKUP_EMPTY

    def lesson(self, topic: str) -> tuple[str, str]:
        lesson = LESSONS[topic]
        section = self.sections[lesson.source]
        return f"{lesson.exercise}\n\n[Đọc tài liệu FastAPI]({section.metadata['source_url']})", lesson.code

    def retrieve(self, question: str, topic: str, *, strategy: str = "auto", core: bool = False):
        if self.encoder is None:
            raise RuntimeError("The query encoder is unavailable.")
        store = PortableStore(
            self.documents, vectors=self.matrix, embed_query=self.encoder.query,
            topics=CORE_TOPICS if core else None,
        )
        retriever = Retrieval(store, topic=None if topic == "all" else topic)
        if strategy == "compare":
            return retriever.compare(question, 5)
        return retriever.search(question, k=ANSWER_TOP_K, strategy=strategy)

    def generate(self, question: str, ranking: list[Document]) -> dict:
        if self.chat is None:
            raise RuntimeError("The answer model is unavailable.")
        started = perf_counter()
        context = answer_context(ranking)
        answer = generate_answer(question, context, self.chat.invoke)
        return {
            "answer": answer,
            "citations": source_list(cited_passages(answer, context)),
            "insufficient_evidence": answer == INSUFFICIENT_EVIDENCE,
            "context_section_ids": [doc.metadata["section_id"] for doc in context],
            "seconds": round(perf_counter() - started, 3),
        }


def create_app(tutor: DocTutor, gpu=None, *, evaluate: bool = False) -> gr.Blocks:
    def ask_model(question: str, topic: str) -> dict:
        return tutor.generate(question, tutor.retrieve(question, topic))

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
        try:
            question = question_text(question)
            if topic not in tutor.lookup_indexes:
                raise ValueError("Chọn một chủ đề hợp lệ.")
        except ValueError as exc:
            return str(exc), "", ""
        if tutor.chat is None:
            return AI_UNAVAILABLE, "", ""
        try:
            result = ai_job(question, topic)
        except Exception as exc:
            LOGGER.warning("AI request failed: %s", type(exc).__name__)
            return AI_UNAVAILABLE, "", ""
        answer = result["answer"]
        sample = PYTHON_EXAMPLE.search(answer)
        links = "\n\n".join(
            f"[{item['number']}. {tutor.sections[item['section_id']].metadata['title']}]({item['url']})"
            for item in result["citations"]
        )
        return (answer[:sample.start()].rstrip(), sample["code"].strip(), links) if sample else (answer, "", links)

    choices = [(TOPIC_LABELS[key], key) for key in ("all", *TOPICS) if key in tutor.lookup_indexes]
    lessons = [(TOPIC_LABELS[key], key) for key in TOPICS if key in tutor.topics]
    first_lesson = lessons[0][1]
    instructions, starter_code = tutor.lesson(first_lesson)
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
                explanation = gr.Markdown("Bạn có thể hỏi AI hoặc đọc tài liệu trước.")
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
        sample_topic.change(tutor.lesson, sample_topic, [practice, sample_code], queue=False, api_name="lesson")
        request.click(
            tutor.lookup, [question, topic], excerpts, queue=False, api_visibility="private",
        ).success(ask, [question, topic], [explanation, code, citations], api_name="ask", concurrency_id="model")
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
    tutor = DocTutor(Path(os.getenv("DOCTUTOR_PORTABLE_DIR") or DEFAULT_DIRECTORY))
    gpu = None
    if os.getenv("SPACE_ID") and os.getenv("DOCTUTOR_CPU_ONLY") != "1":
        try:
            import spaces

            tutor.load_models("cuda")
            gpu = spaces.GPU
            LOGGER.info("ZeroGPU models and portable index are ready.")
        except Exception as exc:
            LOGGER.warning("AI startup failed: %s", type(exc).__name__)
    elif device := os.getenv("DOCTUTOR_TRANSFORMERS_DEVICE"):
        tutor.load_models(device)
    app = create_app(tutor, gpu, evaluate=bool(gpu) and os.getenv("DOCTUTOR_ENABLE_EVALUATION") == "1")
    app.launch(theme=gr.themes.Soft(primary_hue="teal", neutral_hue="slate"))


if __name__ == "__main__":
    main()
