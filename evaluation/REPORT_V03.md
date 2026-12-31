# Nghiệm thu FastAPI DocTutor v0.3 beta

Bản beta chạy Gradio trên Hugging Face ZeroGPU miễn phí, dùng phiên đã đăng nhập trên Space riêng tư. Kho FastAPI `0.128.0` có 135 mục thuộc 10 chủ đề, gồm 49 mục bổ sung từ Testing, Bigger Applications, CORS và Request Files. Mười bài mẫu có liên kết tới mã nguồn tài liệu tại tag `0.128.0`.

## Xác minh ZeroGPU và tra cứu dự phòng

Space kiểm thử sáu chủ đề đã tải được cả hai checkpoint Qwen trên tài khoản miễn phí. Hai phiên đã đăng nhập nhận đúng nguồn. Ví dụ `GET /magazines` qua hai kiểm tra HTTP với FastAPI `0.128.0`. [Báo cáo kiểm thử sáu chủ đề](zerogpu_smoke/README.md)

Trên beta, khi ZeroGPU từ chối một lượt hỏi do quota, app hiển thị trạng thái AI không khả dụng. Cùng phiên đó, tra cứu CPU trả HTTP 200 và liên kết ghim phiên bản trong 0,91 giây. Trong bài đo 20 lượt tra cứu ấm từ hai phiên ở revision `349c78a`, p95 HTTP đạt **0,282 giây**. Số đo p95 của luồng AI trên beta cần một lượt kiểm tra đủ mẫu sau khi quota làm mới.

## Truy xuất trên ZeroGPU

So sánh hai hồ sơ 6 và 10 chủ đề bằng cùng checkpoint embedding, ma trận vector, phép xếp hạng và bộ 40 câu trong phạm vi v0.2. Hồ sơ 6 chủ đề lọc bốn nhóm mới trước khi xếp hạng. Bộ beta bổ sung 20 câu giữ riêng và 10 câu ngoài phạm vi. Kết quả dưới đây từ revision `34cea59f6d287ebcf35f28f1188c1f9e114bdbf0`. [Bộ v0.2](acceptance_v02.jsonl) · [Bộ v0.3](acceptance_v03.jsonl)

| Cách truy xuất | v0.2 trên 6 chủ đề | v0.2 trên 10 chủ đề | 20 câu mới trên 10 chủ đề |
| --- | ---: | ---: | ---: |
| Auto | 39/40 | **39/40** | **20/20** |
| Vector | 33/40 | 33/40 | 20/20 |
| BM25 | 36/40 | 36/40 | 18/20 |
| Hybrid | 36/40 | 39/40 | 19/20 |

`auto` đạt hai ngưỡng truy xuất đề xuất là ≥36/40 và ≥18/20. Ngữ cảnh của `auto` có mục nguồn kỳ vọng cho 10/10 câu code cũ và 4/4 câu code mới. Bộ v0.2 giữ nguyên quy ước lịch sử, trong đó CORS từng ngoài phạm vi. Câu về CORS được chấm là có căn cứ trong bộ beta.

## Ví dụ Python và câu ngoài phạm vi

Ở lượt ZeroGPU đầu, 10/10 câu ngoài phạm vi báo thiếu căn cứ. Ví dụ CORS được duyệt đã vượt kiểm tra preflight và route. Một ví dụ APIRouter thiếu thao tác gắn router vào app, một số đáp án khác không qua kiểm tra định dạng. Bản sau bổ sung ràng buộc JSON và kiểm tra mã chạy độc lập, tên hàm test và tên trường multipart.

Ở revision `cf1bddb`, hai ví dụ v0.2 được sinh và đều vượt kiểm tra HTTP. Chỉ một trong hai dẫn mục nguồn kỳ vọng. Một ca khác bị giữ lại vì ví dụ chưa qua kiểm tra. Quota miễn phí chặn các lượt sinh còn lại. Kết quả theo dõi được giữ theo revision để tránh tính đáp án từ hai cấu hình vào cùng lượt nghiệm thu.

Ollama local được dùng làm phép đối chiếu độc lập. Bộ v0.3 ban đầu đạt 3/4 ca code. Ca tải tệp dùng sai tên trường multipart và trả 422. Sau khi bổ sung kiểm tra tên trường và chạy riêng ca này với cùng ngữ cảnh, **4/4** ví dụ có nguồn phù hợp và vượt kiểm tra hành vi. Ollama trả thiếu căn cứ cho **10/10** câu ngoài phạm vi. Ở bộ cũ, lần chạy riêng ca `c05` sau khi sửa ưu tiên truy xuất đã trích đúng mục dependency. Kết hợp lượt này với các kết quả đã duyệt cho **9/10** ví dụ có nguồn phù hợp và qua kiểm tra HTTP. Ca `c31` vẫn giữ lại ví dụ.

## Trạng thái và cách chạy tiếp

Bộ test repo đạt **49 test**, với bài kiểm tra Gradio chạy riêng trong môi trường tương thích. Pipeline Linux đã được thêm vào GitHub Actions. Gói staging được dựng trong `data/space-beta`, chứa cấu hình Space, dependency đã ghim, ứng dụng, corpus, vector và giấy phép tài liệu. Corpus và vector được xác minh qua manifest, gồm revision encoder và hash corpus.

Hạng mục còn mở là ngưỡng code và từ chối ngoài phạm vi trên cùng revision ZeroGPU, cộng phép đo p95 AI trên beta. Bản chạy được để kiểm tra riêng tư. Mốc phát hành cần chờ các hạng mục này đạt. [Space beta riêng tư](https://huggingface.co/spaces/josh4fun/fastapi-doctutor-beta-staging)

Benchmark lưu từng lượt sinh đã hoàn thành và dừng khi quota từ chối. Xem hướng dẫn lệnh trong README. Dùng `--resume` với cùng revision, chỉ mục, tập câu hỏi và chế độ sinh để tiếp tục kết quả đã lưu. [Hướng dẫn nghiệm thu](../README.md#gradio-and-private-zerogpu-staging)

Hai kết quả ZeroGPU của revision hiện tại nằm trong `data/beta-v02-final.json` và `data/beta-v03-final.json`. Cả hai đã có kết quả truy xuất và đang ở trạng thái `quota`. Để chạy tiếp, dùng đúng các đường dẫn đó cho `--output` cùng `--resume`. Kết quả đối chiếu Ollama có chấm lại hành vi nằm trong `data/beta-v02-ollama-dependency-recheck.json` và `data/beta-v03-ollama-upload-recheck.json`.
