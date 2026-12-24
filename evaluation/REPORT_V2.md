# Kiểm tra lại luồng sinh ví dụ Python

Bản sửa dùng lại chỉ mục FastAPI 0.128.0. Chế độ mặc định `auto` dùng vector cho câu hỏi giải thích. Với yêu cầu viết code, nó giữ tối đa ba ứng viên BM25 có xét code rồi bổ sung ứng viên từ xếp hạng hợp nhất với vector. Streamlit và CLI dùng chung chế độ mặc định.

Lời giải, mã Python và số nguồn được nhận qua các trường riêng. Yêu cầu viết code đưa route, khóa JSON và ID đã nêu vào phần điều kiện rõ ràng. Bộ kiểm tra cú pháp chỉ sửa dạng decorator có dấu bằng sai chỗ tại dòng Python báo lỗi. Pyflakes kiểm tra tên chưa khai báo. Khi còn lỗi, mô hình được thử sửa một lần. Ứng dụng phân tích tĩnh trước khi hiển thị đoạn mã.

## Kết quả hồi quy

| Phép đo trên 5 câu code cũ | Tuần 3 | Bản sửa |
|---|---:|---:|
| Có mục chuẩn trong ngữ cảnh đưa vào mô hình | 0/5 | 5/5 |
| Trích mục hỗ trợ cách dùng API | 0/5 | 5/5 |
| Ví dụ chạy đúng hành vi được chấm | 2/5 | 5/5 |
| Đồng thời đúng nguồn và chạy đúng | 0/5 | 5/5 |

Ví dụ dependency ở câu `qa-09` còn nhận hai tham số tùy chọn `q` và `skip` từ mã mẫu. Hai route khai báo đúng đường dẫn, dùng chung alias và trả đúng JSON theo đề bài được chấm. [Kết quả hồi quy](regression_results.json) · [Nhận xét từng ví dụ](regression_results.reviewed_examples.json)

## Bộ giữ riêng mới

Bộ giữ riêng có 20 câu trong phạm vi, gồm 5 câu yêu cầu ví dụ Python, và 3 câu ngoài phạm vi. Nguồn chuẩn và các điều kiện HTTP, JSON hoặc header được ghi trước khi chạy. [Bộ câu hỏi](acceptance_v2.jsonl)

| Phương pháp | Hit@5 | MRR@5 | Có nguồn chuẩn trong ngữ cảnh ở các câu code |
|---|---:|---:|---:|
| Auto | 19/20 | 0,7292 | 5/5 |
| Vector | 16/20 | 0,5558 | 1/5 |
| BM25 | 19/20 | 0,7792 | 5/5 |
| Hybrid | 16/20 | 0,5850 | 2/5 |

Các câu code dùng tối đa bốn đoạn tài liệu. Hit@5 của cả nhóm tính trên 20 câu trong phạm vi. Đợt hỏi đáp dùng `auto`, cùng cấu hình với demo.

| Tiêu chí nghiệm thu | Ngưỡng | Kết quả |
|---|---:|---:|
| Auto tìm đúng mục trong top 5 | 16/20 | 19/20 |
| Ví dụ vừa dẫn đúng mục hỗ trợ vừa đạt kiểm tra HTTP | 4/5 | 5/5 |
| Ví dụ đạt cả HTTP, nguồn và tên alias được yêu cầu | 4/5 | 4/5 |
| Báo thiếu căn cứ trên ba câu ngoài phạm vi mới | 3/3 | 3/3 |

Năm ví dụ đều qua `TestClient` trên FastAPI `0.128.0` và dẫn mục tài liệu hỗ trợ. Câu `v2-09` dùng chung alias `PagingDep` cho hai route và trả đúng JSON. Tên alias trong đề bài là `Paging`. Kiểm tra tên alias thủ công ghi nhận câu này chưa đáp ứng đầy đủ. Bộ kiểm thử chỉ chạy đoạn mã đã được xem và khớp SHA-256 lưu trong bản duyệt. [Kết quả từng câu](v2_results.json) · [Nhận xét và mã băm](v2_results.reviewed_examples.json)

## Kiểm tra câu ngoài phạm vi

Bản đầu của lượt V2 đạt 1/3. Hai câu gọi đích danh `BackgroundTasks` và `StaticFiles` dẫn nhầm tài liệu. Với câu hỏi giải thích gọi đích danh lớp hay API Python dạng CamelCase qua các cụm như «dùng» hoặc «khai báo», ứng dụng hiện kiểm tra tên đầy đủ trong các đoạn truy xuất. Nếu thiếu tên, ứng dụng trả thông báo thiếu căn cứ ngay. Kiểm tra với ngữ cảnh đã lưu của các câu giải thích trong phạm vi cho thấy quy tắc này không chặn câu nào.

| Lượt chạy | Báo thiếu căn cứ |
|---|---:|
| Ba câu ngoài phạm vi trong lần chạy V2 ban đầu | 1/3 |
| Chạy lại ba câu đó sau khi thêm kiểm tra | 3/3 |
| Ba câu mới về `StreamingResponse`, `OAuth2PasswordBearer` và Excel | 3/3 |

Cả hai lượt sau bản sửa đều dùng Ollama cục bộ. Hai câu API trong mỗi lượt được chặn trước khi gọi mô hình sinh. Câu Excel được mô hình đánh giá theo các đoạn truy xuất. Ba câu chạy lại được trích từ V2 để tái hiện kết quả. [Câu hỏi chạy lại](scope_v2_retest.jsonl) · [Kết quả chạy lại](scope_v2_retest_results.json) · [Câu hỏi mới](scope_v3.jsonl) · [Kết quả câu mới](scope_v3_results.json)
