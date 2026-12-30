# Kịch bản kiểm thử trong phiên beta FastAPI DocTutor

**Phiên đầu diễn ra từ 17:00 đến 17:30 ngày 30/12/2026 (GMT+7).** Dùng URL HTTPS trong thông báo của người điều phối. DocTutor trả lời bằng tiếng Việt dựa trên tài liệu FastAPI `0.128.0`.

## Phân vai và chuẩn bị

- **Người điều phối** theo dõi PowerShell trên máy phát hành, báo lúc bắt đầu từng lượt, nhận phản hồi trong nhóm thử và kiểm tra các lỗi ảnh hưởng nhiều người.
- **Người thử A và B** mở URL trong hai phiên trình duyệt độc lập ngoài tailnet. Có thể dùng hai thiết bị hoặc dùng cửa sổ thường và cửa sổ riêng tư trên thiết bị kết nối Internet với Tailscale tắt. A thử câu hỏi giải thích, B thử câu yêu cầu mã.
- **Những người cùng thử** có thể thực hiện lượt câu hỏi thực tế và gửi kết quả vào cùng nhóm đã nhận URL. Mỗi người gửi một câu AI rồi chờ kết quả trước khi gửi tiếp.

| Giờ gợi ý (GMT+7) | Hoạt động |
| --- | --- |
| 17:00–17:05 | A và B kiểm tra mở trang, Tra cứu và Bài mẫu. |
| 17:05–17:12 | A và B gửi hai câu AI gần nhau, đồng thời thử Tra cứu và Bài mẫu. |
| 17:12–17:25 | Thử câu ngoài phạm vi, câu hỏi thực tế và ghi nhận sai lệch. |
| 17:25–17:30 | Tổng hợp kết quả và xác nhận URL đóng khi hết phiên. |

## Lượt 1 · Tra cứu và Bài mẫu

1. A và B mở URL và kiểm tra trang hiển thị tên **FastAPI DocTutor** cùng phiên bản tài liệu `0.128.0`.
2. Nhập `Dùng TestClient thế nào?`, chọn **Kiểm thử** trong **Chủ đề**, rồi bấm **Tra cứu tài liệu**. Trong tab **Tra cứu**, mở một liên kết về TestClient và kiểm tra URL nguồn có `/blob/0.128.0/`.
3. Mở tab **Bài mẫu**, chọn **Kiểm thử** ở **Chủ đề bài mẫu** và kiểm tra nội dung bài, mã mẫu cùng liên kết **Đọc tài liệu FastAPI**.

Lượt đạt khi cả hai phiên mở được trang, đọc được một nguồn phù hợp và xem được bài mẫu có mã.

## Lượt 2 · Hai câu AI gần đồng thời

1. A và B chuẩn bị câu tương ứng, giữ chủ đề **Tất cả** và bấm **Hỏi AI** gần nhau theo hiệu lệnh của người điều phối.

   | Người thử | Câu hỏi | Kết quả cần thấy |
   | --- | --- | --- |
   | A | Làm sao dùng TestClient gọi endpoint đồng bộ và kiểm tra response.status_code? | Giải thích bằng tiếng Việt về cách dùng TestClient và kiểm tra mã trạng thái, kèm nguồn phù hợp. |
   | B | Viết file Python cho GET /maintenance. Raise HTTPException với status 429, detail Slow down, và header Retry-After mang giá trị 20. | Có nguồn hỗ trợ và có mã Python cho `GET /maintenance`. Mã dùng `HTTPException` với trạng thái `429`, nội dung `Slow down` và header `Retry-After` có giá trị chuỗi `"20"`. |

2. Trong lúc ít nhất một lượt AI còn chờ, dùng một tab khác đã mở sẵn để bấm **Tra cứu tài liệu** cho câu về TestClient và mở **Bài mẫu → Kiểm thử**. Giữ nguyên các tab đang chờ AI.
3. A và B đo từ khi bấm **Hỏi AI** đến lúc thấy câu trả lời và nguồn, hoặc đến khi thấy báo lỗi. Ghi số giây quan sát được, tình trạng hàng đợi nếu thấy và liên kết nguồn. Người thử Tra cứu ghi thời gian từ khi bấm đến khi thấy kết quả.

Lượt đạt khi hai câu AI trả đúng nội dung cần kiểm tra và Tra cứu cùng Bài mẫu mở được trong lúc AI đang xử lý. Mốc tham chiếu của phép đo nghiệm thu là **p95 không quá 2 giây cho Tra cứu ấm** và **p95 không quá 60 giây cho AI**. Các số đo trong phiên giúp phát hiện lượt chậm và bổ sung dữ liệu cho báo cáo.

## Lượt 3 · Câu ngoài phạm vi và câu hỏi thực tế

1. Một người nhập `Làm thế nào gộp hai bảng Excel theo mã sản phẩm?` và bấm **Hỏi AI**. Kết quả mong đợi là thông báo **Tài liệu hiện có chưa đủ để trả lời câu hỏi này.**
2. Mỗi người có thể hỏi một câu FastAPI mình thực sự quan tâm. Nếu cần câu mẫu, dùng `Dùng UploadFile hay bytes nếu tệp tải lên có thể lớn?`. Đọc câu trả lời và mở nguồn để kiểm tra nguồn có hỗ trợ ý chính hay không.
3. Ghi riêng các trường hợp thiếu nguồn, nguồn trỏ nhầm mục, mã thiếu yêu cầu, phản hồi chậm và thông báo lỗi. Với câu hỏi thực tế, có thể ghi thêm phần nào hữu ích hoặc khó hiểu.

## Xử lý phản hồi trong lúc thử

| Hiện tượng | Người thử làm gì | Người điều phối làm gì |
| --- | --- | --- |
| AI chờ lâu, báo bận, timeout hoặc không khả dụng | Ghi thời gian và nguyên văn thông báo nếu có. Dùng **Tra cứu tài liệu** hoặc **Bài mẫu** để tiếp tục. | Kiểm tra Tra cứu và Bài mẫu từ một phiên khác. Ghi rõ lỗi nằm ở AI hay ở cả trang. |
| AI có câu trả lời nhưng thiếu nguồn, dẫn sai nguồn hoặc mã sai yêu cầu | Gửi câu hỏi, kết quả mong đợi, chi tiết sai và URL nguồn nếu có. | Đối chiếu với câu hỏi và tài liệu đã trích. Gộp báo cáo trùng và giữ một ví dụ tái hiện được. |
| URL không tải hoặc cả Tra cứu lẫn Bài mẫu lỗi | Ghi giờ, trình duyệt, loại mạng và thông báo hiển thị. | Nhờ một phiên ngoài tailnet kiểm tra lại, rồi đối chiếu trạng thái Funnel, trang loopback và PowerShell trên máy phát hành. Nếu cần dừng phiên, dùng tín hiệu bên dưới và báo trong nhóm thử. |

Người điều phối có thể dừng sớm bằng lệnh sau trong cửa sổ PowerShell thứ hai trên máy phát hành.

```powershell
New-Item -ItemType File -Path 'D:\My workspace\Project\AI\langchain-rag\data\prebeta-window.stop'
```

## Mẫu phản hồi gửi trong nhóm thử

Sao chép một mẫu cho mỗi lỗi hoặc kết quả cần ghi nhận. Có thể đính kèm ảnh chụp phần kết quả để người điều phối dễ đối chiếu.

```text
Lượt và người thử —
Giờ gửi (GMT+7) —
Thiết bị, trình duyệt và loại mạng —
Câu hỏi hoặc thao tác —
Kết quả mong đợi —
Kết quả quan sát được —
Thời gian chờ (giây) —
URL nguồn hoặc nguyên văn thông báo nếu có —
Tra cứu và Bài mẫu còn dùng được —
```

## Chốt phiên

1. Trước giờ đóng, A và B gửi tóm tắt các lượt đã thực hiện, trạng thái từng lượt và lỗi còn mở. Người điều phối ghi một kết quả cho từng lượt và gom các phản hồi trùng.
2. Lúc **17:30 (GMT+7)**, người điều phối xác nhận PowerShell báo `No serve config`. Một người thử tải lại URL từ mạng ngoài tailnet để xác nhận trang đã ngừng phục vụ.
3. Người điều phối gửi lại cho nhóm kết quả ngắn gọn gồm lượt đạt, lỗi cần xử lý, tình trạng dự phòng Tra cứu và Bài mẫu, cùng giờ đã xác nhận đóng URL.
