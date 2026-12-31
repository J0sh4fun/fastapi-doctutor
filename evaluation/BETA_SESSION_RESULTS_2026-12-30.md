# Kết quả kiểm thử trình duyệt trong phiên beta ngày 30/12/2026

Kiểm thử trên máy phát hành qua URL HTTPS, dùng Edge InPrivate và Chrome Incognito trong hai cửa sổ riêng. Nguồn FastAPI được ghim ở bản `0.128.0`. [Kịch bản kiểm thử](BETA_SESSION_TEST_SCRIPT.md)

| Lượt | Kết quả | Quan sát |
| --- | --- | --- |
| Mở trang, Tra cứu và Bài mẫu | Đạt trên cả hai trình duyệt | Cả hai hiển thị FastAPI DocTutor và bản `0.128.0`. Tra cứu tìm được mục Using TestClient và mở được [nguồn đã ghim](https://github.com/fastapi/fastapi/blob/0.128.0/docs/en/docs/tutorial/testing.md#L9). Bài mẫu Kiểm thử hiển thị mã kiểm thử `GET /ping` và liên kết nguồn. |
| Hỏi AI về TestClient trong Edge | Đạt phần giải thích và nguồn | Trợ lý giải thích cách gửi yêu cầu và dùng `assert` kiểm tra `response.status_code`. Ví dụ tùy chọn dùng `async def` cho route dù câu hỏi nêu endpoint đồng bộ. |
| Hỏi AI về `GET /maintenance` trong Chrome | Đạt | Có [nguồn về header lỗi](https://github.com/fastapi/fastapi/blob/0.128.0/docs/en/docs/tutorial/handling-errors.md#L72). Mã hiển thị qua kiểm tra trên FastAPI `0.128.0` với HTTP 429, JSON `{"detail": "Slow down"}` và header `Retry-After: 20`. |
| Tra cứu và Bài mẫu khi AI đang xử lý | Đạt | Tab Chrome phụ thực hiện Tra cứu lúc 17:19:45 và mở Bài mẫu Kiểm thử lúc 17:19:52. Kết quả TestClient và bài mẫu có nguồn trong lúc máy chủ còn sinh câu trả lời cho Edge. |
| Câu Excel ngoài phạm vi | Đạt | Edge hiện “Tài liệu hiện có chưa đủ để trả lời câu hỏi này.” |
| Câu thực tế về tệp lớn | Đạt | Chrome giải thích vì sao nên dùng `UploadFile` cho tệp lớn và mở được [mục UploadFile](https://github.com/fastapi/fastapi/blob/0.128.0/docs/en/docs/tutorial/request-files.md#L69). Nguồn mô tả `SpooledTemporaryFile`. |

Hai lượt Hỏi AI được gửi lúc **17:19:13** và **17:19:28 (GMT+7)**. Đối chiếu thao tác với log Ollama, lượt Chrome mất khoảng **21 giây** và lượt Edge khoảng **38 giây** từ khi gửi đến khi máy chủ mô hình sinh xong. Các mốc này dùng log máy chủ làm điểm kết thúc. Kiểm thử trình duyệt ghi nhận chức năng và các lượt cụ thể, còn p95 được tính trong phép đo nghiệm thu riêng.

**Ghi nhận giao diện.** Tra cứu hiển thị ký hiệu Markdown nguồn như `/// info` và `{.internal-link target=_blank}` dưới dạng văn bản. Liên kết tiêu đề nguồn đã mở thành công trên cả hai trình duyệt.

**Chốt phiên.** Funnel tự đóng lúc **17:30 (GMT+7)**. Kiểm tra lúc **17:30:09** ghi nhận kết nối mới qua relay công khai hết thời gian chờ. Tailscale báo `No serve config`. [Bằng chứng đóng phiên](../data/prebeta-window-closed.json)
