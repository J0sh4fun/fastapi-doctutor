---
title: FastAPI DocTutor beta
sdk: gradio
sdk_version: '6.34.0'
python_version: '3.12.12'
app_file: gradio_app.py
preload_from_hub:
  - Qwen/Qwen3-Embedding-0.6B config.json,model.safetensors,tokenizer.json,tokenizer_config.json,merges.txt,vocab.json 97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3
  - Qwen/Qwen3-4B-Instruct-2507 config.json,generation_config.json,model.safetensors.index.json,model-00001-of-00003.safetensors,model-00002-of-00003.safetensors,model-00003-of-00003.safetensors,tokenizer.json,tokenizer_config.json,merges.txt,vocab.json cdbee75f17c01a7cc42f958dc650907174af0554
---

# FastAPI DocTutor

Đặt câu hỏi bằng tiếng Việt về 10 chủ đề trong Tutorial FastAPI `0.128.0`. Đọc phần giải thích, ví dụ Python và đoạn nguồn từ phiên bản tài liệu đã ghim. Chế độ **Tra cứu tài liệu** và **Bài mẫu** hoạt động trên CPU khi ZeroGPU không khả dụng.

Tài liệu trong `data/portable/corpus.json` đến từ bản phát hành FastAPI `0.128.0`. Giấy phép đi kèm trong `FASTAPI-LICENSE`.

Spaces cài `gradio[oauth,mcp]` và gói `spaces` theo runtime. Pydantic được ghim ở phiên bản tương thích với Gradio MCP.
