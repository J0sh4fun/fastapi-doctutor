# FastAPI DocTutor trên Windows CPU + GPU

Ứng viên chạy Gradio trên Windows, dùng Ollama `0.40.26`, Python `3.13.5`, Gradio `6.34.0` và LangChain Core `1.9.7`. Encoder Qwen3 0.6B chạy trên CPU tại `127.0.0.1:11456`. Qwen3 4B Instruct Q4_K_M chạy qua CUDA v12 tại `127.0.0.1:11457` trên Quadro T2000 4 GiB, driver `610.60`, với ngữ cảnh 6.144 token và một lượt sinh đồng thời. Hai tiến trình chạy với `OLLAMA_NO_CLOUD=1`. Kho FastAPI `0.128.0` gồm 135 mục trong 10 chủ đề và 10 bài mẫu.

Manifest chỉ mục lưu digest encoder `ac6da0dfba84a81fdbfbaf330198c33cd77c4cdfc53e8bc50eb581914a15621d` và corpus SHA-256 `b27b4511f77fb6cbb512413fbcabc126c74c5e14ed07b65910df20cb3a04d971`. Benchmark và Gradio dùng cùng corpus, Chroma và hai địa chỉ Ollama. [Manifest chỉ mục](../data/beta-ollama/index.json) · [Cấu hình và model đang nạp](../data/cpu-gpu-runtime.json)

## Hai phiên Gradio trên loopback

Lượt lạnh `d33` hoàn thành trong **58,097 giây** từ lúc gửi yêu cầu. Trong lượt này, máy chủ mô hình sinh mất **5,28 giây** để khởi động tiến trình chạy mô hình. Ollama ghi nhận 23/37 lớp mô hình sinh trên GPU, khoảng 60% bộ nhớ mô hình sinh ở VRAM và không dùng VRAM cho encoder.

Máy có **31,7 GiB RAM**. Tại thời điểm lấy mẫu sau khi làm ấm, Ollama báo encoder dùng khoảng **1,15 GiB RAM**. Mô hình sinh dùng khoảng **1,44 GiB RAM** và **2,15 GiB VRAM**, tính theo phần bộ nhớ Ollama báo cho model. Working set quan sát của tiến trình Python chạy Gradio vào khoảng **231 MiB**. [Dữ liệu runtime](../data/cpu-gpu-runtime.json)

| Ca | Chờ hàng đợi | Xử lý theo client | Tổng | Kết quả |
| --- | ---: | ---: | ---: | --- |
| `d33` | 0,905 s | 40,275 s | 41,180 s | Có nguồn |
| `d39` | 41,180 s | 18,967 s | 60,147 s | Có nguồn và mã |
| `d34` | 0,760 s | 43,079 s | 43,839 s | Có nguồn |
| `d40` | 43,839 s | 20,661 s | 64,500 s | Có nguồn và mã |

Hai lượt tra cứu cùng lúc AI đang chạy đều có nguồn và p95 quan sát là **0,037 giây**. Cả **4/4** lượt AI ấm trả có nguồn, với **0 timeout** và p95 quan sát **64,500 giây** từ lúc gửi đến khi nhận kết quả. Mẫu local nhỏ này cao hơn ngưỡng 60 giây trước khi tính đường truyền Funnel. [Số đo từng lượt](../data/cpu-gpu-local-latency.json)

Lượt thử `LLAMA_ARG_FIT_TARGET=512` giữ khoảng trống mục tiêu 512 MiB và chuyển 29/37 lớp lên GPU. Mô hình sinh dùng khoảng 2,62 GiB VRAM theo Ollama. Cùng bốn ca phát triển trả **4/4** câu có nguồn và **0 timeout**. Lượt lạnh gồm **49,150 giây** từ lúc gửi yêu cầu, trong đó tiến trình chạy mô hình khởi động trong **5,53 giây**. Hai lượt tra cứu trong lúc AI đang chạy đều có nguồn và p95 **0,031 giây**. p95 AI là **51,972 giây**, thời gian xử lý theo client là **33,703 giây** và thời gian chờ quan sát lớn nhất là **32,751 giây**. [Số đo từng lượt](../data/cpu-gpu-fit512-local-latency.json) · [Cấu hình và model đang nạp](../data/cpu-gpu-fit512-runtime.json)

Ở mức dự phòng 768 MiB, Ollama chuyển 26/37 lớp lên GPU và ghi nhận khoảng 2,38 GiB VRAM cho mô hình sinh. p95 AI của bốn lượt ấm là **58,846 giây**, với **4/4** câu có nguồn và **0 timeout**. p95 tra cứu của hai lượt đồng thời là **0,015 giây**. Lượt lạnh hoàn thành trong **52,653 giây**, trong đó tiến trình chạy mô hình khởi động trong **3,77 giây**. p95 chờ hàng đợi quan sát là **20,345 giây**. [Số đo từng lượt](../data/cpu-gpu-fit768-local-latency.json) · [Cấu hình và model đang nạp](../data/cpu-gpu-fit768-runtime.json)

## Nghiệm thu chất lượng

Hai tập giữ riêng được chạy trên kho 10 chủ đề. Mọi cách truy xuất dùng cùng chỉ mục. Câu trả lời được sinh từ kết quả `auto`.

| Bộ câu hỏi | Auto Hit@5 | Vector Hit@5 | BM25 Hit@5 | Hybrid Hit@5 |
| --- | ---: | ---: | ---: | ---: |
| v0.2 | **39/40** | 33/40 | 36/40 | 38/40 |
| v0.3 | **20/20** | 20/20 | 18/20 | 19/20 |

Ở v0.2, **9/10** ví dụ có nguồn hỗ trợ, đáp ứng yêu cầu đề bài và vượt kiểm tra hành vi trên FastAPI `0.128.0`. Ca `c38` hoàn thành trong **44,219 giây** và qua ba kiểm tra HTTP. Ca `c31` trả lời có nguồn trong **43,743 giây** và ví dụ bị ẩn do chưa qua xác minh. [Kết quả v0.2](../data/cpu-gpu-acceptance-v02.json) · [Mã đã duyệt v0.2](../data/cpu-gpu-acceptance-v02.reviewed_examples.json)

Ở v0.3, **4/4** ví dụ có nguồn hỗ trợ, đáp ứng yêu cầu đề bài và vượt kiểm tra hành vi. CORS được chấm trong phạm vi bộ beta và qua kiểm tra preflight. Ca `n16` đọc nội dung bằng `await attachment.read()`, hoàn thành trong **23,175 giây** và qua cả hai kiểm tra multipart. Cả **10/10** câu ngoài phạm vi trả thông báo thiếu căn cứ. [Kết quả v0.3](../data/cpu-gpu-acceptance-v03.json) · [Mã đã duyệt v0.3](../data/cpu-gpu-acceptance-v03.reviewed_examples.json)

Ở mức dự phòng 512 MiB, cả bốn phương thức truy xuất giữ các số Hit@5 trên. Chất lượng v0.3 vẫn đạt **4/4** ví dụ và **10/10** câu ngoài phạm vi. Hồi quy v0.2 đạt **8/10** ví dụ vì cả `c31` lẫn `c38` đều trả giải thích có nguồn và ẩn mã chưa qua xác minh. Cấu hình này vượt ngưỡng độ trễ local nhưng thiếu một ví dụ v0.2 để nghiệm thu. [Kết quả v0.2 ở 512 MiB](../data/cpu-gpu-fit512-acceptance-v02.json) · [Kết quả v0.3 ở 512 MiB](../data/cpu-gpu-fit512-acceptance-v03.json)

Ở mức dự phòng 768 MiB, các số Hit@5 cũng giữ nguyên, v0.3 đạt **4/4** ví dụ và **10/10** câu ngoài phạm vi. Hồi quy v0.2 đạt **8/10**, với cùng hai ca bị ẩn mã. Cấu hình mặc định giữ mức dự phòng 1.024 MiB vì đây là cấu hình đạt cả hai ngưỡng chất lượng. [Kết quả v0.2 ở 768 MiB](../data/cpu-gpu-fit768-acceptance-v02.json) · [Kết quả v0.3 ở 768 MiB](../data/cpu-gpu-fit768-acceptance-v03.json)

## Khả năng phục hồi

Nhóm Gradio kiểm tra hàng đợi ở giới hạn một ca chạy và sáu ca chờ. Lượt vượt giới hạn nhận HTTP 503, còn Tra cứu và Bài mẫu vẫn có kết quả. Nhóm này cũng kiểm tra timeout, mất kết nối máy chủ sinh, chỉ mục Chroma hỏng và corpus hỏng. Khi corpus lỗi, giao diện trả lỗi dữ liệu.

Ứng viên dựng được wheel từ bản giải nén sạch. Bộ chính có **51 ca đạt** với một nhóm Gradio được bỏ qua theo dependency. Môi trường Gradio chạy riêng **6 ca đạt**. Chỉ mục Chroma trong gói chứa đủ **135 mục** và corpus có đúng hash của lượt nghiệm thu.

## Diễn tập qua Funnel

Tailscale `1.106.6` chuyển tiếp HTTPS trên cổng 8443 tới riêng Gradio loopback. Hai phiên Gradio client độc lập trên cùng máy đo kết nối qua IPv4 công khai của relay, phân giải bằng DNS công khai và xác minh chứng chỉ theo hostname. Cấu hình dự phòng 1.024 MiB được dùng vì đã đạt các ngưỡng chất lượng. Lượt kiểm tra trước khi mở chạy trên loopback với mô hình lạnh, ghi 36,165 giây sinh và 3,02 giây khởi động tiến trình mô hình. Lượt làm ấm đo qua HTTPS mất 31,308 giây, được ghi riêng.

| Chỉ số qua HTTPS | Mẫu | Kết quả |
| --- | ---: | ---: |
| Tra cứu có nguồn trong lúc AI chạy | 10 | 10/10 |
| p95 tra cứu ấm | 10 | **0,961 giây** |
| AI ấm có nguồn | 20 | 20/20 |
| Timeout AI | 20 | 0 |
| p95 chờ theo client | 20 | 46,847 giây |
| p95 sinh theo máy chủ | 20 | 48,889 giây |
| p95 từ lúc gửi đến kết quả AI | 20 | **87,571 giây** |

Hai lượt chậm nhất là `d33` và `d34` khi cả hai phiên gửi câu trong cùng một cặp. Chúng mất 97,406 và 87,571 giây, gồm 46,847 và 50,604 giây chờ hàng đợi. p95 Tra cứu đạt ngưỡng 2 giây. p95 AI cao hơn ngưỡng 60 giây **27,571 giây**. [Kết quả HTTPS từng lượt](../data/cpu-gpu-funnel-latency.json) · [Thời gian sinh trên máy chủ](../data/cpu-gpu-funnel-server-timings.json)

Đóng phiên foreground làm Tailscale trở về `No serve config`. Kết nối mới qua relay của phiên đầu không truy cập được ứng dụng. Sau lượt kiểm tra lại trên loopback, mở lại Funnel trả HTTP 200. Khi dừng riêng máy chủ sinh, Hỏi AI báo lỗi, Tra cứu trả nguồn trong **1,014 giây** và Bài mẫu vẫn có liên kết ghim phiên bản. Sau lượt diễn tập thứ hai, Tailscale lại báo `No serve config` và kết nối mới qua relay công khai không truy cập được ứng dụng. [Lượt đóng đầu](../data/cpu-gpu-funnel-closed.json) · [Mở lại](../data/cpu-gpu-funnel-reopened.json) · [Dự phòng khi AI lỗi](../data/cpu-gpu-funnel-ai-down.json) · [Lượt đóng cuối](../data/cpu-gpu-funnel-final-closed.json)

Trạng thái bàn giao là ứng viên CPU + GPU đã đóng gói và Funnel đã tắt. Lịch beta còn chờ đạt ngưỡng AI. [Gói Windows](../data/fastapi-doctutor-cpu-gpu-candidate.zip) · [Báo cáo CPU và HTTPS trước đó](REPORT_CPU_FUNNEL.md) · [Hướng dẫn vận hành và khôi phục](../README.md#windows-beta-through-tailscale-funnel)

## Cải thiện độ trễ cho câu hỏi giải thích

Ứng viên mới trả ngay lời giải thích có nguồn nếu mã tùy chọn không qua kiểm tra. Mã tùy chọn hợp lệ vẫn được hiển thị. Yêu cầu viết mã vẫn được kiểm tra và có thể yêu cầu mô hình sửa một lần. Nếu phản hồi đầu chưa đọc được, ứng dụng vẫn có thể gọi lại để sửa định dạng.

Cùng máy Quadro T2000, mức dự phòng 1.024 MiB và hai cặp câu phát triển, p95 AI local của bốn lượt ấm giảm từ **64,500** xuống **42,744 giây**. Hai câu giải thích `d33` và `d34` hoàn thành trong **14,963** và **22,016 giây**, đều có nguồn. Hai câu yêu cầu mã `d39` và `d40` vẫn trả mã. Lượt lạnh `d33` mất **30,432 giây**, với tiến trình mô hình khởi động trong **4,53 giây**. [Số đo local sau sửa](../data/cpu-gpu-optional-code-local.json)

Chạy lại hai tập giữ riêng trên cấu hình 1.024 MiB. `auto` đạt **39/40** Hit@5 ở v0.2 và **20/20** ở v0.3. Cả 9 ví dụ v0.2 và 4 ví dụ v0.3 đã qua kiểm tra hành vi trên FastAPI `0.128.0` có cùng mã Python như lượt trước và tiếp tục trích nguồn hỗ trợ. Ca `c31` vẫn bị ẩn ví dụ. Cả **10/10** câu ngoài phạm vi báo thiếu căn cứ. [Kết quả v0.2 sau sửa](../data/cpu-gpu-optional-code-acceptance-v02.json) · [Kết quả v0.3 sau sửa](../data/cpu-gpu-optional-code-acceptance-v03.json)

Lượt diễn tập dùng lại 20 lượt trên cùng bộ câu hỏi và hai phiên client qua relay công khai từ máy đo. Lượt làm ấm được ghi riêng. Cả 20 lượt AI có nguồn và **0 timeout**. Tra cứu có nguồn ở cả 10 lượt trong lúc AI đang chạy.

| Chỉ số p95 qua HTTPS | Trước | Sau |
| --- | ---: | ---: |
| Tra cứu ấm | 0,961 giây | **0,826 giây** |
| Chờ theo client | 46,847 giây | **23,698 giây** |
| Sinh theo máy chủ | 48,889 giây | **27,875 giây** |
| Từ lúc gửi đến kết quả AI | 87,571 giây | **45,905 giây** |

Tra cứu đạt ngưỡng 2 giây và AI đạt ngưỡng 60 giây trong lượt diễn tập. Lượt chậm hơn của `d33` giảm từ **97,406** xuống **41,780 giây**, còn `d34` giảm từ **87,571** xuống **25,509 giây**. Tailscale báo `No serve config` sau khi đóng phiên. Kết nối mới qua relay xác nhận URL thử đã ngừng phục vụ. Lịch beta công khai vẫn chờ chủ dự án chốt. [Kết quả HTTPS sau sửa](../data/cpu-gpu-optional-code-funnel-latency.json) · [Thời gian sinh trên máy chủ](../data/cpu-gpu-optional-code-funnel-server-timings.json) · [Xác minh đã đóng](../data/cpu-gpu-optional-code-funnel-closed.json) · [Gói Windows cập nhật](../data/fastapi-doctutor-cpu-gpu-optional-code-candidate.zip)

## Xác nhận trước phiên beta ngày 30/12/2026

Ứng viên được khởi động từ bản giải nén mới của gói Windows đã xác minh SHA-256. Tra cứu và một lượt Hỏi AI có nguồn đạt trên loopback trước khi mở URL diễn tập lúc **16:06**. Chủ dự án xác nhận từ thiết bị ngoài tailnet rằng cả hai phiên trình duyệt nhận câu trả lời có nguồn, ca `GET /maintenance` có mã Python, và cả Tra cứu lẫn Bài mẫu mở được. Lượt này xác nhận chức năng trình duyệt. Số p95 dùng kết quả của 20 lượt qua relay ở phần trên. [Biên bản trình duyệt](../data/prebeta-browser-observations.json)

Đã đóng URL thử lúc **16:13 (GMT+7)**. Tailscale báo `No serve config` và kết nối mới qua relay hết thời gian chờ. Chủ dự án chốt phiên beta **17:00–17:30 ngày 30/12/2026 (GMT+7)**. Lệnh vận hành đã được kiểm tra ở chế độ xác minh cấu hình và gói. Khi chạy cho phiên beta, lệnh kiểm tra loopback trước giờ mở và tắt Funnel ở giờ đóng. [Kết quả đóng URL thử](../data/prebeta-browser-closed.json) · [Cấu hình phiên beta](../data/prebeta-release-window.json) · [Lệnh vận hành](../data/prebeta-window.ps1) · [Bản nháp thông báo](../data/prebeta-announcement-draft.md)
