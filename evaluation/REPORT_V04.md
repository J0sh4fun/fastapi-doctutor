# Nghiệm thu FastAPI DocTutor 0.4 beta

Bản local bổ sung kho **Tài liệu của tôi** trong Gradio. Bộ thử tạo bốn tệp mẫu PDF, DOCX, HTML và XLSX. Ollama `0.40.26` chạy Qwen3 Embedding 0.6B trên CPU và Qwen3 4B Q4 qua CUDA trên Quadro T2000.

## Kho tài liệu tải lên

| Tiêu chí | Ngưỡng | Kết quả |
| --- | ---: | ---: |
| Đủ vị trí nguồn cần thiết trong 5 kết quả đầu | 17/20 | **20/20** |
| Câu trả lời đúng và trích dẫn đúng các vị trí nguồn | 17/20 | **20/20** |
| Báo thiếu căn cứ | 4/4 | **4/4** |

Bộ có 16 câu tra cứu một tệp (4 câu mỗi định dạng), 4 câu cần kết hợp hai tệp và 4 câu thiếu căn cứ. Trích dẫn được đối chiếu với tên tệp và vị trí chính xác. Thời gian hỏi đáp trung vị là 4,25 giây, p95 là 5,67 giây trên 24 câu. Thời gian nhập từng tệp mẫu từ 0,66 đến 1,40 giây. [Kết quả từng câu](../data/v04-uploads-acceptance-final.json)

Kiểm tra Gradio trực tiếp trên localhost xác nhận luồng tải tệp, hỏi bằng tiếng Việt, chọn nguồn để xem đoạn trích và xóa tệp. Các test kiểm tra thêm tải trùng, thay thế bị gián đoạn, truy xuất lại sau khi khởi động và dọn chỉ mục khi thao tác xóa bị gián đoạn.

## Hồi quy FastAPI DocTutor

| Tiêu chí v0.2 | Ngưỡng | Kết quả |
| --- | ---: | ---: |
| `auto` tìm được nguồn chấp nhận trong top 5 | 36/40 | **39/40** |
| Ví dụ Python có nguồn và qua kiểm thử HTTP | 9/10 | **9/10** |
| Báo thiếu căn cứ trên hồ sơ sáu chủ đề | 10/10 | **10/10** |

Vector đạt 33/40, BM25 đạt 36/40 và hybrid đạt 38/40. Ca `c31` tiếp tục trả giải thích có nguồn và ẩn ví dụ sau bước xác minh, giống bản beta trước. [Kết quả FastAPI](../data/v04-fastapi-code.json) · [Ca ngoài phạm vi](../data/v04-fastapi-scope.json) · [Báo cáo beta trước](REPORT_BETA2.md)

## Kiểm thử ứng dụng

- Môi trường FastAPI ghim phiên bản chạy `python -m pytest -q` với 59 test qua. Hai mô-đun phụ thuộc Gradio hoặc bộ đọc tệp được chạy ở môi trường riêng.
- Môi trường Gradio chạy `python -m pytest -q tests/test_gradio_app.py tests/test_uploads.py` với 12 test qua.
- Luồng chạy và lệnh lặp lại benchmark kho tải lên nằm trong phần [Ask about your documents](../README.md#ask-about-your-documents).
