# Ứng viên FastAPI DocTutor cho phiên beta thứ hai

Nguồn tài liệu và môi trường kiểm tra ví dụ dùng FastAPI `0.128.0`. Hai lượt Edge InPrivate và Chrome Incognito ngày 30/12/2026 đại diện cho hai người thử. [Biên bản phiên đầu](BETA_SESSION_RESULTS_2026-12-30.md)

## Phản hồi và cách tái hiện

| Ghi nhận | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Edge và Chrome hiển thị cú pháp MkDocs trong Tra cứu | Chọn **Kiểm thử**, nhập `Dùng TestClient thế nào?`, mở mục **Using TestClient**. | Hiển thị ghi chú, lệnh `pip install httpx`, khối mã Python và liên kết trong đoạn trích. Tiêu đề và liên kết tài liệu nội bộ trỏ tới bản `0.128.0`. |
| Edge hiển thị route `async def` trong ví dụ tùy chọn cho câu hỏi về endpoint đồng bộ | Gửi câu `d31` trong [bộ phát triển](dev_v03.jsonl). | Trả giải thích và nguồn. Ví dụ tùy chọn chỉ hiển thị khi kiểu route đúng với câu hỏi. |
| Windows PowerShell hiện **Select** trước giờ mở | Khởi động launcher trước cửa sổ đã duyệt. Khi cửa sổ hiện **Select**, bấm **Esc** rồi kiểm tra mốc preflight, giờ mở và xác nhận HTTPS. | Một biên bản mới cho mỗi lần chạy. Nếu dùng `-ResumeWindow`, phiên giữ giờ đóng đã duyệt. |

Phiên đầu cũng ghi nhận Tra cứu và Bài mẫu hoạt động khi AI xử lý, câu Excel báo thiếu căn cứ và câu hỏi về tệp lớn dẫn tới mục `UploadFile`. Ca `GET /maintenance` đã qua kiểm tra HTTP trong phiên đầu và trong lượt chạy lại. [Bằng chứng câu phát triển](../data/beta2-local/dev-results.json) · [Kiểm tra HTTP](../data/beta2-local/dev-http.json)

## Nghiệm thu CPU + GPU

Encoder chạy trên CPU tại cổng `11456`, mô hình sinh Qwen 4B Q4 chạy qua CUDA trên Quadro T2000 tại cổng `11457` với mức dự phòng VRAM mặc định 1.024 MiB. Bảng dùng `auto` để chấm tiêu chí phát hành và so sánh Hit@5 của cả bốn chiến lược. [Kết quả v0.2](../data/beta2-local/acceptance-v02.json) · [Kết quả v0.3](../data/beta2-local/acceptance-v03.json)

| Tập | Auto | Vector | BM25 | Hybrid | Ví dụ có nguồn và qua kiểm tra HTTP |
| --- | ---: | ---: | ---: | ---: | ---: |
| v0.2 | 39/40 | 33/40 | 36/40 | 38/40 | 9/10 |
| v0.3 | 20/20 | 20/20 | 18/20 | 19/20 | 4/4 |

Ca `c31` của v0.2 trả giải thích có nguồn và ẩn mã vì chưa qua xác minh. Ca `d31` trả giải thích có nguồn. Ca yêu cầu route async trả `async def`, với kiểm tra `GET /ping` cho HTTP 200. Ca `d39` cho HTTP 429, JSON `{"detail": "Slow down"}` và `Retry-After: 20`. [HTTP v0.2](../data/beta2-local/http-v02.xml) · [HTTP v0.3](../data/beta2-local/http-v03.xml)

Cả 10 ca ngoài phạm vi của v0.2 báo thiếu căn cứ trên hồ sơ sáu chủ đề. Trên hồ sơ beta mười chủ đề, câu `s01` của bộ v0.2 nhận câu trả lời có nguồn vì beta đã bổ sung CORS. Cả 10 ca ngoài phạm vi của v0.3 báo thiếu căn cứ trên hồ sơ beta. Hai tệp nghiệm thu giữ nguyên. [Ca ngoài phạm vi v0.2 trên sáu chủ đề](../data/beta2-local/scope-v02-core.json) · [Lượt đối chiếu trên mười chủ đề](../data/beta2-local/scope-v02.json)

Edge InPrivate và Chrome Incognito đã kiểm tra DOM trên loopback trong hai phiên headless riêng. Cả hai hiển thị tiêu đề, ghi chú, khối lệnh, ví dụ Python và URL tài liệu ghim. [Kết quả trình duyệt](../data/beta2-local/browser-loopback.json) · [Ảnh Edge](../data/beta2-local/edge-lookup.png) · [Ảnh Chrome](../data/beta2-local/chrome-lookup.png)

Bản giải nén sạch của gói diễn tập qua 59 test chính, với một lượt skip dành cho môi trường Gradio riêng. Môi trường Gradio qua đủ 7 test.

Lượt đo loopback qua hai phiên có 20/20 câu AI có nguồn, 0 timeout và 10/10 lượt Tra cứu có nguồn. p95 Tra cứu là 0,043 giây, p95 AI là 52,795 giây và p95 chờ hàng đợi là 25,679 giây. [Kết quả loopback](../data/beta2-local/latency-loopback.json)

## Khung giờ được duyệt

| Hoạt động | Mở (GMT+7) | Đóng (GMT+7) |
| --- | --- | --- |
| Diễn tập HTTPS | 22:00 ngày 30/12/2026 | 22:30 ngày 30/12/2026 |
| Beta thứ hai, sau khi đạt các tiêu chí | 12:00 ngày 31/12/2026 | 12:30 ngày 31/12/2026 |

Windows PowerShell 5.1 đã chạy preflight, xác nhận mở loopback lúc 20:00:50 và đóng lúc 20:03:00 ngày 30/12. Kiểm tra mã băm và thời gian qua với cả PowerShell 5.1 và 7. Lượt loopback dùng tiến trình nền. Hướng dẫn ghi cách thoát **Select** bằng **Esc** cho phiên dùng console tương tác. [Biên bản mở loopback](../data/beta2-local/ps51-195905/ready.json) · [Biên bản đóng loopback](../data/beta2-local/ps51-195905/finished.json)

Windows đã hẹn preflight công khai lúc 21:55. Lượt diễn tập đo 20 câu AI từ hai phiên độc lập trên máy phát hành qua relay HTTPS công khai. Ngưỡng p95 là 2 giây cho Tra cứu ấm và 60 giây cho AI. Bằng chứng mở, đóng, số mẫu, timeout và thời gian chờ được lưu trong thư mục riêng của phiên diễn tập. [Cấu hình diễn tập](../data/beta2-20261230/release.json) · [Hướng dẫn vận hành](../README.md#funnel-rehearsal-and-beta-windows)

Lần mở lúc 22:00 nhận HTTP 200 qua relay, nhưng Windows PowerShell 5.1 chưa đọc được mã thoát của tiến trình kiểm tra nên launcher không ghi biên bản sẵn sàng. Đã xác nhận lần mở này đóng qua JSON của Tailscale và kết nối mới qua relay. Sau khi giữ handle tiến trình cho tới khi đọc mã thoát, `-ResumeWindow` xác nhận HTTPS sẵn sàng lúc 22:02:46 với giờ đóng 22:30. [Bằng chứng lần đầu](../data/beta2-20261230/window/open.json) · [Biên bản đóng lần đầu](../data/beta2-20261230/window/closed.json) · [Biên bản tiếp tục](../data/beta2-20261230/window-resume/ready.json)

## Kết quả HTTPS

Hai client trên máy phát hành kết nối qua relay công khai, xác minh TLS theo hostname. Mẫu làm ấm được ghi riêng. Cả 20 lượt AI và 10 lượt Tra cứu có nguồn, với 0 timeout. [Số đo từng lượt](../data/beta2-20261230/latency-https.json)

| Chỉ số | Số mẫu | Phiên trước | Diễn tập lần này | Ngưỡng |
| --- | ---: | ---: | ---: | ---: |
| p95 Tra cứu ấm | 10 | 0,826 giây | 1,138 giây | 2 giây |
| p95 AI | 20 | 45,905 giây | 48,325 giây | 60 giây |
| p95 chờ hàng đợi theo client | 20 | 23,698 giây | 25,042 giây | |
| p95 xử lý theo client | 20 | 27,165 giây | 29,674 giây | |

Edge InPrivate và Chrome Incognito đều xác nhận bản sửa Tra cứu qua cùng relay sau phép đo. Cả hai hiển thị ghi chú, khối lệnh, ví dụ Python và liên kết nội bộ cùng URL nguồn bản `0.128.0`. [Kết quả trình duyệt HTTPS](../data/beta2-20261230/browser-https.json) · [Ảnh Edge](../data/beta2-20261230/edge-lookup.png) · [Ảnh Chrome](../data/beta2-20261230/chrome-lookup.png)

Funnel bắt đầu đóng đúng 22:30:00 GMT+7. Tailscale trả cấu hình `{}` và kết nối HTTPS mới qua relay hết thời gian chờ. Launcher ghi xác nhận hoàn tất lúc 22:30:09. [Trạng thái Tailscale](../data/beta2-20261230/window-resume/funnel-closed.json) · [Kiểm tra HTTPS sau khi đóng](../data/beta2-20261230/window-resume/closed.json) · [Giờ xác nhận](../data/beta2-20261230/window-resume/finished.json)

Gói ứng viên cuối được tạo từ bản đã diễn tập sau khi đạt các ngưỡng. Kiểm tra độc lập xác nhận 106 tệp trong manifest và mã băm SHA-256 `426E4287C9C5D4FA0DA810B8AF8822176B4A10468AA63999E8E3BF8114F20DBF`. Cấu hình beta ngày 31/12 đã qua `-VerifyOnly` trên Windows PowerShell 5.1 và PowerShell 7 cho khung 12:00–12:30 GMT+7. [Gói Windows](../data/fastapi-doctutor-beta2-candidate.zip) · [Cấu hình beta](../data/beta2-20261230/beta-release.json) · [Kiểm tra bản giải nén](../data/beta2-20261230/clean-tests.json)

## Chốt kiểm thử ngày 31/12/2026

Phiên beta thứ hai bắt đầu mở Funnel lúc 12:00:00 GMT+7 và xác nhận HTTPS lúc 12:00:13. Tra cứu, Bài mẫu và một lượt Hỏi AI mẫu đều hoạt động qua relay công khai. Funnel bắt đầu đóng lúc 12:30:00 và xác nhận đã đóng lúc 12:30:09. [Nhật ký phiên beta](../data/beta2-20261231/beta.log) · [Biên bản đóng](../data/beta2-20261231/window/closed.json)

Lượt kiểm thử bổ sung với cùng gói ứng viên đạt **9/9** ca trên Edge InPrivate của laptop và Chrome của OPPO Reno5 qua mạng di động. Bài mẫu hoạt động khi hai phiên đang hỏi AI. Bốn câu AI hoàn tất trong **24,34–51,36 giây**. Khi chạy trên FastAPI `0.128.0`, mẫu `GET /maintenance` trả HTTP 429 và đúng header, còn mẫu tải tệp trả tên hai tệp multipart. Funnel được xác nhận đã đóng lúc **16:22:36 GMT+7**. [Kết quả từng lượt](../data/beta2-cross-device-20261231/REPORT.md) · [Kiểm tra HTTP](../data/beta2-cross-device-20261231/examples-http.json) · [Biên bản đóng](../data/beta2-cross-device-20261231/window/closed.json)

Kiểm thử vận hành và các kịch bản mô phỏng đã hoàn tất. Phản hồi của người thử độc lập còn thiếu trong hồ sơ. Số đo p95 ở trên dùng tập 20 lượt của buổi diễn tập HTTPS.

## Đối chiếu khi khôi phục

Giữ gói beta thứ hai cùng cấu hình phát hành, biên bản và kết quả từng lượt trong `data/`. Đối chiếu SHA-256 với cấu hình trước khi giải nén, rồi kiểm tra qua loopback theo hướng dẫn Windows. [Gói beta thứ hai](../data/fastapi-doctutor-beta2-candidate.zip) · [Cấu hình và kết quả nghiệm thu](../data/beta2-20261230/verified.json) · [Hướng dẫn khôi phục](../README.md#funnel-rehearsal-and-beta-windows)

Gói dùng cho phiên beta đầu được giữ làm mốc khôi phục với SHA-256 `596993E82FC97FCF566C1095DCC3E4DADF9A096AC342901FC69524D0BCBFE87C`. [Gói phiên beta đầu](../data/fastapi-doctutor-cpu-gpu-optional-code-candidate.zip)
