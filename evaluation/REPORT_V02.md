# Nghiệm thu FastAPI DocTutor v0.2

Demo tiếp tục chạy Streamlit, CLI và Ollama trên máy cá nhân. Chỉ mục FastAPI `0.128.0` tăng từ 33 lên 86 mục. Chỉ mục cũ được dùng làm đường cơ sở và giữ ở thư mục dữ liệu riêng với chỉ mục nghiệm thu mới.

| Chủ đề | Số mục |
| --- | ---: |
| Path Parameters | 20 |
| Query Parameters | 6 |
| Request Body | 11 |
| Response Model | 22 |
| Dependencies | 14 |
| Handling Errors | 13 |

Streamlit mặc định chọn **Tất cả**. Khi chọn một chủ đề, cả Chroma và BM25 lọc tài liệu trước khi xếp hạng. Khối mã Python dùng nút sao chép của Streamlit và phần giải thích, trích dẫn được hiển thị riêng.

## Cách đo

Bộ nghiệm thu có 40 câu trong phạm vi gồm 15 câu về các chủ đề cũ, 20 câu về các chủ đề mới và 5 câu kết hợp. Trong đó có 10 câu yêu cầu mã Python. Bộ đánh giá có thêm 10 câu ngoài phạm vi, gồm cả yêu cầu viết mã cho các API không thuộc kho tài liệu. Câu hỏi, mã mục được chấp nhận và điều kiện HTTP được giữ nguyên giữa các lượt chạy. [Bộ phát triển](dev_v02.jsonl) · [Bộ nghiệm thu](acceptance_v02.jsonl)

Chạy bốn phương pháp trên cùng chỉ mục sáu chủ đề. Đo Hit@5 và MRR@5 trên các câu trong phạm vi. Dùng chế độ `auto` và tối đa bốn mục nguồn để sinh câu trả lời. Duyệt mã và nguồn đã dẫn trước khi chạy code qua `TestClient` với FastAPI `0.128.0`.

Mỗi ca mã được chấm cả nguồn lẫn hành vi. Bộ kiểm thử gửi được JSON với `POST`, kiểm tra mã trạng thái, nội dung phản hồi và header theo từng đề bài. `422` được chấm theo mã trạng thái ở các ca không quy định nội dung lỗi. Ca alias còn xác nhận alias được dùng tại cả hai route.

## Kết quả truy xuất

| Cách truy xuất | Hit@5 | MRR@5 | Mục chuẩn có trong ngữ cảnh mã |
| --- | ---: | ---: | ---: |
| `auto` | **39/40** | **0,8008** | **10/10** |
| Vector | 33/40 | 0,6654 | 4/10 |
| BM25 | 36/40 | 0,7050 | 10/10 |
| Hybrid | 34/40 | 0,6808 | 4/10 |

Chế độ `auto` ưu tiên mục có tiêu đề khớp với tham số decorator được nêu đích danh, ví dụ `response_model_exclude_unset`. Với yêu cầu có tham số truy vấn mặc định hoặc alias dependency, nó đưa các ví dụ khớp từ khóa lên trước để giữ căn cứ sát đề bài trong bốn mục ngữ cảnh.

Với `auto`, mức Hit@5 theo nhóm là 15/15 cho chủ đề cũ, 19/20 cho chủ đề mới và 5/5 cho câu hỏi kết hợp. Các nhóm này thuộc bộ nghiệm thu v0.2.

## Hồi quy trên bộ câu hỏi v0.1

Chạy lại `acceptance_v2.jsonl` trên bản `6cdd8eb` với chỉ mục 33 mục và trên v0.2 với chỉ mục 86 mục. Giữ mô hình embedding và phiên bản tài liệu như nhau. Bộ câu hỏi này khác bộ 40 câu của v0.2.

| Phương pháp | Hit@5 v0.1 | Hit@5 v0.2 | MRR@5 v0.1 | MRR@5 v0.2 |
| --- | ---: | ---: | ---: | ---: |
| `auto` | 19/20 | 17/20 | 0,7292 | 0,6333 |
| Vector | 16/20 | 13/20 | 0,5558 | 0,4333 |
| BM25 | 19/20 | 18/20 | 0,7792 | 0,7750 |
| Hybrid | 16/20 | 18/20 | 0,5850 | 0,5917 |

Với `auto`, số câu code cũ có mục chuẩn trong bốn mục ngữ cảnh giảm từ 5/5 xuống 4/5. Kho mới và thay đổi cách xếp hạng đều có thể ảnh hưởng tới kết quả này. [So sánh từng câu](v02_retrieval_regression.json)

## Kết quả nghiệm thu

| Tiêu chí | Ngưỡng | Kết quả |
| --- | ---: | ---: |
| Có mục chuẩn trong top 5 với `auto` | 36/40 | **39/40** |
| Mã dẫn đúng nguồn, qua kiểm tra hành vi và đáp ứng đề bài | 9/10 | **9/10** |
| Báo thiếu căn cứ cho câu ngoài phạm vi | 10/10 | **10/10** |

`c31` yêu cầu dùng `response_model` trực tiếp trên decorator của `GET /profile`. Mô hình bỏ từ khóa này dù đã thử sửa. Ứng dụng hiển thị phần giải thích có nguồn cùng thông báo rằng ví dụ chưa được xác minh. `c05` dùng đúng `LimitDep` trên cả hai route và đúng giá trị mặc định. Ví dụ còn hai tham số query tùy chọn `q` và `skip` từ tài liệu.

Bảy câu ngoài phạm vi về các API được gọi tên nhận thông báo thiếu căn cứ trước bước sinh. Ba câu ngoài lĩnh vực lập trình nhận thông báo từ mô hình. [Kết quả từng câu](v02_results.json) · [Nhận xét và mã băm của chín ví dụ được duyệt](v02_results.reviewed_examples.json)

Kết quả lưu các lượt chạy lại của những câu chịu ảnh hưởng bởi thay đổi về ngữ cảnh hoặc bộ kiểm tra mã. `generation_run` ghi lượt tạo đoạn trả lời được chấm, `previous_generation` và `recheck_history` lưu kết quả trước đó khi có. Các câu có ngữ cảnh và luồng xử lý giữ nguyên dùng kết quả Ollama của lượt đầu.

Trên máy chạy Ollama bằng CPU, trung vị xếp hạng bốn phương pháp là khoảng 0,26 giây mỗi câu. Trung vị sinh cho 10 câu code là 48,52 giây, gồm thời gian sửa mã và chờ mô hình nếu có. Kết quả JSON ghi số giây từng ca cùng phiên bản gói, mã nhận diện mô hình và thông tin chỉ mục.

## Kiểm tra bàn giao

- `python -m pytest` chạy bộ kiểm thử ứng dụng dùng fixture. Workflow GitHub Actions dùng bộ này trên Windows.
- Chạy `evaluation/test_examples.py` với `DOCTUTOR_EVAL_RESULTS` trỏ đến `v02_results.json` cho kết quả chín ca đạt và một ca thiếu ví dụ đã xác minh (`c31`). Bốn kiểm tra bổ sung với body bị thiếu hoặc thiếu trường bắt buộc đều trả `422`.
- Mở Streamlit tại localhost, chọn **Dữ liệu yêu cầu** và hỏi cách viết `POST /notes`. Giao diện trả mã Python, cả bốn liên kết nguồn thuộc trang Request Body của tag `0.128.0`, và nút sao chép chuyển sang **Copied** sau khi bấm.

Các lệnh cài đặt, lập lại chỉ mục và tái chạy benchmark nằm trong [README.md](../README.md).
