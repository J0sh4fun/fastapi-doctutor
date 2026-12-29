"""Temporary private Space entry point that prepares the portable vector index."""

from pathlib import Path
from tempfile import mkdtemp

import gradio as gr
import spaces

from fastapi_doctutor.portable import VECTORS_FILE, read_corpus, write_vectors
from fastapi_doctutor.transformers_backend import QwenEncoder

DOCUMENTS, DIGEST = read_corpus(Path(__file__).parent / "data" / "portable")
ENCODER = QwenEncoder("cuda")


@spaces.GPU(duration=65)
def export_vectors() -> str:
    directory = Path(mkdtemp(prefix="doctutor-index-"))
    write_vectors(directory, DOCUMENTS, DIGEST, ENCODER.documents)
    return str(directory / VECTORS_FILE)


if __name__ == "__main__":
    with gr.Blocks(title="FastAPI DocTutor · Chỉ mục", analytics_enabled=False) as app:
        gr.Markdown("# Dựng chỉ mục FastAPI DocTutor")
        build = gr.Button("Tạo vector và tải xuống")
        result = gr.File(label="Chỉ mục vector")
        build.click(export_vectors, outputs=result, api_name="export_vectors")
    app.queue(max_size=1, api_open=False).launch()
