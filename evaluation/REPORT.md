# Báo cáo nghiệm thu tuần 3

FastAPI DocTutor trả lời câu hỏi tiếng Việt bằng tài liệu FastAPI `0.128.0`. Đợt nghiệm thu dùng 33 đoạn từ ba mục tài liệu về tham số truy vấn, dependency và xử lý lỗi. [Bản phát hành FastAPI](https://github.com/fastapi/fastapi/releases/tag/0.128.0)

## Kết quả nghiệm thu

| Tiêu chí | Ngưỡng | Kết quả | Trạng thái |
|---|---:|---:|---|
| Vector tìm đúng mục trong top 5 | 16/20 | 16/20 | Đạt |
| Ví dụ Python vừa đúng nguồn vừa chạy đúng | 4/5 | 0/5 | Chưa đạt |
| Báo thiếu căn cứ với câu ngoài phạm vi | 3/3 | 3/3 | Đạt |

Demo chưa đạt nghiệm thu tổng thể. Hai ví dụ chạy đúng yêu cầu HTTP và cả hai đều dẫn sai mục nguồn. [Bộ câu hỏi](acceptance.jsonl) · [Câu trả lời, kết quả truy xuất và thời gian từng ca](results.json)

## Truy xuất

| Phương pháp | Top 5 trên bộ phát triển | Top 5 trên bộ nghiệm thu | MRR@5 trên bộ nghiệm thu |
|---|---:|---:|---:|
| Vector Chroma | 5/6 | 16/20 (80%) | 0,6875 |
| BM25 | 4/6 | 16/20 (80%) | 0,7250 |
| Hybrid | 5/6 | 17/20 (85%) | 0,7267 |

Hit@5 ghi nhận một lượt đạt khi ít nhất một mục nguồn kỳ vọng xuất hiện trong 5 kết quả đầu. MRR@5 lấy trung bình nghịch đảo hạng của mục đúng đầu tiên và tính 0 nếu vắng mặt. Ba câu ngoài phạm vi được dùng ở bước hỏi đáp.

Ba phương pháp dùng cùng 33 đoạn. BM25 tách từ và chuẩn hóa chữ hoa, thường trên tiêu đề và văn bản tiếng Anh. Cách hybrid xếp hạng lại 10 ứng viên đầu mỗi phương pháp bằng Reciprocal Rank Fusion với hằng số 60. [Rank-BM25](https://pypi.org/project/rank-bm25/) · [Reciprocal Rank Fusion](https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf)

Vector được chọn làm mặc định trước khi chạy bộ giữ riêng. Trên bộ phát triển, vector và hybrid cùng đạt 5/6. MRR@5 của vector là 0,6389 và của hybrid là 0,6250. Cấu hình vector đạt ngưỡng 16/20 trên bộ nghiệm thu. Có thể chạy riêng hybrid hoặc BM25 bằng tùy chọn `--retriever` trong CLI.

## Kết quả hỏi đáp

Mô hình nhận 3 đoạn đầu của vector, cùng cấu hình với demo. Ở 4 trong 5 câu yêu cầu code, mục kỳ vọng vắng mặt trong top 5. Ở câu còn lại, mục đúng đứng thứ 4 và nằm ngoài ngữ cảnh gửi cho mô hình.

| Câu | Mục nguồn được dẫn | Kiểm tra mã sinh ra |
|---|---|---|
| `qa-01` · Giá trị mặc định | Mục tạo dependency | Lỗi cú pháp ở decorator của `/catalog`. |
| `qa-05` · Chuyển kiểu boolean | Mục kết hợp path và query parameter | Đạt cả ba ca gồm bỏ tham số, `on` và `false`. |
| `qa-09` · Dùng chung alias dependency | Mục tạo dependency | Trả `{"limit":{"limit":5}}` thay cho `{"limit":5}`. |
| `qa-13` · Trả 404 theo ID | Mục minh họa phản hồi lỗi | Khai báo ID dạng số nên `/widgets/known` trả 422. |
| `qa-16` · Header lỗi tùy chỉnh | Mục thay exception handler | Đạt mã 400, nội dung JSON và header `X-Error`. |

Ba câu về `UploadFile`, `CORSMiddleware` và `openpyxl` đều nhận thông báo thiếu căn cứ. Thời gian sinh cho 8 câu dao động **26,13–72,05 giây** trên CPU, trung vị khoảng **47,97 giây**. [Nhận xét về từng mục nguồn](reviewed_examples.json)

## Cài đặt và chạy lại

- Tạo môi trường Python mới, cài dự án cùng nhóm `[test]`, tải lại bản FastAPI `0.128.0` và dựng 33 đoạn Chroma từ đầu. Lệnh lập chỉ mục kết thúc sau 34,68 giây theo bộ đếm của CLI.
- Streamlit khởi động từ môi trường mới. Lượt thử trên giao diện về tham số tùy chọn mở được liên kết đúng mục nguồn sau 52,56 giây.
- **12 bài kiểm thử ứng dụng đạt**. Trong 5 bài pytest chạy ví dụ nghiệm thu, 2 đạt và 3 tái hiện lỗi mã ở bảng trên. Test chỉ chạy khối mã ứng dụng đã được duyệt và xác nhận mã băm.
- Môi trường dùng Python 3.13.5, Chroma 1.5.9, LangChain Core 1.9.6, LangChain Ollama 1.2.0, Streamlit 1.69.0 và Rank-BM25 0.2.2. Ollama 0.40.25 chạy cục bộ trên CPU với `qwen3-embedding:0.6b` và `qwen3:4b-instruct-2507-q4_K_M`. [Phiên bản và mã định danh đầy đủ](results.json)
- Xem lệnh cài đặt, chạy Streamlit và chạy lại đánh giá trong [README.md](../README.md). [Mẫu cấu hình PowerShell](../config.example.ps1)
