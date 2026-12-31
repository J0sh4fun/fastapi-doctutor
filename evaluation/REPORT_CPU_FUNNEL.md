# Nghiệm thu FastAPI DocTutor trên CPU

Ứng dụng dùng Gradio, kho FastAPI `0.128.0` và Ollama Qwen 4B Q4 trên máy Windows hiện có. Tailscale Funnel là đường mở URL HTTPS trong các khung giờ beta công bố. [Hướng dẫn vận hành](../README.md#windows-beta-through-tailscale-funnel)

## Môi trường và cấu hình

Máy có Intel Core i7-9850H, 12 luồng logic và 31,73 GiB RAM. Cache Transformers đọc được encoder nhưng thiếu trọng số sinh câu trả lời 4B. Phương án Ollama dùng `qwen3-embedding:0.6b`, `qwen3:4b-instruct-2507-q4_K_M` và đúng 135 mục trong chỉ mục Chroma. Ollama báo 0 byte VRAM cho cả hai mô hình trong phép thử.

Ca sinh mã TestClient có nguồn mất **72,79 giây** ở lượt đầu và **29,45 giây** ở lượt ấm tiếp theo. Đây là hai lượt hỏi trực tiếp trên loopback, chưa gồm thời gian xếp hàng của người dùng.

## Lượt đối chiếu đầu tiên

| Bộ câu hỏi | Auto | Vector | BM25 | Hybrid | Ví dụ đạt | Ngoài phạm vi |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| v0.2 trên 6 chủ đề | 39/40 | 33/40 | 36/40 | 35/40 | | |
| v0.2 trên 10 chủ đề | 39/40 | 33/40 | 36/40 | 38/40 | 8/10 | |
| v0.3 trên 10 chủ đề | 20/20 | 20/20 | 18/20 | 19/20 | 3/4 | 10/10 |

Ca `c31` và `c38` vượt thời hạn sinh câu trả lời. Ca `n16` trích nguồn về UploadFile nhưng giữ lại mã chưa qua kiểm tra. Các ví dụ đạt có nguồn kỳ vọng và đã chạy lại trên FastAPI `0.128.0`. Lượt này chạy trên mã nguồn v0.3 với môi trường pytest có LangChain Core `1.9.6`. Môi trường Gradio dùng LangChain Core `1.9.7`, nên kết quả lượt đầu là đường đối chiếu cho lần chạy cùng môi trường phát hành.

Các tệp kết quả nằm trong `data/cpu-funnel-acceptance-v02.json` và `data/cpu-funnel-acceptance-v03.json`. Bộ câu hỏi giữ riêng giữ nguyên. [Tập v0.2](acceptance_v02.jsonl) · [Tập v0.3](acceptance_v03.jsonl)

## Kiểm tra lại với môi trường Gradio

Lượt chạy với LangChain Core `1.9.7` vẫn đạt **20/20** Hit@5 với `auto` và **10/10** câu ngoài phạm vi. Kiểm thử hành vi đạt **3/4**. Ca `n16` đã sinh mã đúng tên trường multipart nhưng gọi `await upload.file.read()` trên một tệp đồng bộ. [Kết quả lượt chạy](../data/cpu-funnel-acceptance-v03-rerun.json)

Sau khi bổ sung kiểm tra tĩnh và hướng dẫn dùng phương thức bất đồng bộ của `UploadFile`, lượt kiểm tra riêng ca `n16` có nguồn phù hợp và qua kiểm tra HTTP trên FastAPI `0.128.0`. Lượt này mất **87,914 giây** để sinh câu trả lời. Kết quả này xác minh ca lỗi đã chỉnh. Bản cuối vẫn cần một lượt đầy đủ trên cùng cấu hình. [Lượt kiểm tra lại n16](../data/cpu-funnel-n16-targeted.json)

Ca hồi quy `c38` vẫn vượt thời hạn 90 giây khi chạy lại trong môi trường Gradio với mô hình đã nạp. Ngưỡng ví dụ v0.2 vẫn còn thiếu so với kết quả **8/10** đã xác minh ở lượt đối chiếu. [Lượt kiểm tra lại c38](../data/cpu-funnel-c38-targeted.json)

## Hai phiên trên máy đích

Ba cặp lượt hỏi chạy qua hai phiên Gradio độc lập trên loopback. Cả ba lượt tra cứu đồng thời đều có nguồn, với p95 quan sát **0,033 giây**. AI trả lời có nguồn ở **4/6** lượt và hai lượt rơi về tra cứu sau timeout. Trong bốn lượt có câu trả lời, p95 quan sát là **77,411 giây**, vượt mục tiêu đề xuất **60 giây**. p95 thời gian chờ hàng đợi là **47,234 giây**. Lượt làm ấm được ghi riêng ở **72,541 giây**. Các số này mô tả bài thử local nhỏ. [Dữ liệu hiệu năng local](../data/cpu-funnel-local-latency.json)

Thử giới hạn đoạn tài liệu đầu vào và cho Ollama 4B xử lý hai lượt song song trên bộ phát triển vẫn có hai timeout và một câu yêu cầu ví dụ không có mã. Do đó bản đóng gói giữ một lượt sinh AI tại một thời điểm và giữ toàn văn các đoạn đã truy xuất trong giới hạn ngữ cảnh hiện có. [Kết quả thử ngữ cảnh ngắn](../data/cpu-funnel-compact-dev.json)

Qwen3 1.7B được thử riêng trên CPU với hai lượt đồng thời. **3/4** câu có nguồn kỳ vọng, trong khoảng **60,275–76,070 giây**. Ca `d39` có mã qua kiểm tra HTTP và ca `d31` không trả được JSON hợp lệ. Mô hình nhỏ chưa đáp ứng đồng thời yêu cầu chất lượng và độ trễ, nên bản đóng gói dùng Qwen 4B. [Kết quả thử Qwen3 1.7B](../data/cpu-funnel-small-dev.json)

## Kiểm tra HTTPS công khai

Đã lưu quyền Funnel cho riêng máy chạy DocTutor. Chủ tailnet đã duyệt bật HTTPS Certificates. Trong một phiên thử tạm thời, hai client độc lập kết nối TLS với relay do DNS công khai trả về. Cả hai nhận HTTP 200 cho trang chính, tra cứu và bài mẫu, đồng thời nhận liên kết tài liệu ghim FastAPI `0.128.0`. Phiên này kiểm tra Tra cứu và Bài mẫu. [Biên bản thử HTTPS](../data/cpu-funnel-public-https-check.json)

Sau khi đóng phiên thử, cấu hình Tailscale báo cổng 8443 không hoạt động và không còn endpoint Funnel public. Một kết nối mới qua relay công khai cũng không truy cập được DocTutor. Bài thử AI qua hai phiên ngoài tailnet còn chờ cấu hình CPU đạt các ngưỡng nghiệm thu local.

## Trạng thái phát hành

Đã dựng lại corpus từ snapshot FastAPI trong bản sao nguồn riêng và xác nhận đủ 135 mục cùng hash `b27b4511f77fb6cbb512413fbcabc126c74c5e14ed07b65910df20cb3a04d971`. Bộ test chính có 51 ca đạt và nhóm Gradio được tách sang môi trường tương thích. Cả 3 ca Gradio trong môi trường đó đã đạt.

Bản beta đầy đủ còn thiếu ngưỡng chất lượng ví dụ và độ trễ AI đã chọn. Quy trình vận hành vẫn dùng phiên Funnel theo giờ công bố.
