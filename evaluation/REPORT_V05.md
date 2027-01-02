# Đánh giá ứng viên cải thiện chất lượng hỏi đáp

Ứng viên cải thiện chất lượng trên tài liệu thực tế và đạt các ngưỡng hồi quy hiện có. Hai ngưỡng nghiệm thu mới về truy xuất và trả lời có nguồn vẫn còn thiếu. Kết quả dưới đây là kết quả của ứng viên đã được chốt sau khi xem tập phát triển.

## Bộ đánh giá

Danh mục ghim 12 tài liệu công khai theo URL, nhà xuất bản, giấy phép và SHA-256. Có bốn tài liệu và 24 câu trong tập phát triển, tám tài liệu và 36 câu trong tập nghiệm thu. Hai tập tách theo nhóm tài liệu. Các câu nghiệm thu dùng cùng phiên bản câu hỏi, cùng phiên bản tài liệu và cùng cấu hình mô hình cho 0.4 beta và ứng viên. [Danh mục nguồn và quyền sử dụng](real_documents/manifest.json) · [Tập phát triển](real_documents/dev.jsonl) · [Tập nghiệm thu](real_documents/acceptance.jsonl)

Mỗi câu có căn cứ được chấm theo từng ý, gồm quan hệ giữa đối tượng, giá trị, đơn vị và kỳ dữ liệu khi có. Bảng chấm gắn với đúng câu trả lời đã xem bằng SHA-256. Bộ chấm xác nhận từng ý có tài liệu, vị trí và đoạn chứng cứ tương ứng. [Hướng dẫn chạy lại](../README.md#evaluate-on-real-public-documents)

## Kết quả

| Tập và tiêu chí | 0.4 beta | Ứng viên | Ngưỡng nghiệm thu |
| --- | ---: | ---: | ---: |
| Phát triển · Tìm đủ nguồn trong top 5 | 14/20 | **18/20** | |
| Phát triển · Trả lời đúng và dẫn đúng nguồn | 10/20 | **16/20** | |
| Phát triển · Báo thiếu căn cứ đúng | 4/4 | **4/4** | |
| Nghiệm thu · Tìm đủ nguồn trong top 5 | 10/28 | **17/28** | 25/28 |
| Nghiệm thu · Trả lời đúng và dẫn đúng nguồn | 6/28 | **15/28** | 24/28 |
| Nghiệm thu · Báo thiếu căn cứ đúng | 8/8 | **8/8** | 8/8 |

Trong tập nghiệm thu, bảy câu mới tìm đủ nguồn và chín câu mới đạt cả độ đúng lẫn trích dẫn. Mọi câu đạt ở 0.4 vẫn đạt tiêu chí tương ứng ở ứng viên. [Đầu ra 0.4](../data/v05-baseline-acceptance.json) · [Đầu ra ứng viên](../data/v05-candidate-acceptance.json) · [Phiếu chấm 0.4](../data/v05-baseline-acceptance.review.json) · [Phiếu chấm ứng viên](../data/v05-candidate-acceptance.review.json)

Truy vấn gốc và từ khóa tiếng Anh giúp lấy thêm căn cứ. Đoạn trích XLSX giữ tên sheet, tiêu đề bảng và tên cột hoặc nhóm cột. Ba câu nghiệm thu tra cứu trong workbook ECUK chuyển sang đúng cả giá trị lẫn vùng ô. Ví dụ, câu về sản lượng đường bộ năm 1970 trả 365,4 tỷ hành khách-km cho chở khách và 85 tỷ tấn-km cho chở hàng. [Nguồn workbook ECUK](https://www.data.gov.uk/dataset/26afb14b-be9a-4722-916e-10655d0edc38/energy_consumption_in_the_uk)

Nút thắt lớn nhất còn lại là truy xuất trên nhiều tài liệu cùng chủ đề. Tám trong chín câu đầu về báo cáo và ghi chú phương pháp ECUK thiếu đủ căn cứ trong top 5. Với câu hỏi về tổng tiêu thụ năm 2024, năm kết quả đầu của ứng viên đều là đoạn bìa workbook, còn số liệu cần trả lời nằm trong báo cáo HTML. Cũng có câu về tổng tiêu thụ hộ gia đình được trả lời bằng mức theo từng hộ, cho thấy cần chấm cả đối tượng và đơn vị. [Các ca nghiệm thu](../data/v05-candidate-acceptance.score.json)

## Chi phí thực thi

Hai lượt dùng Ollama `0.40.26`, Qwen3 Embedding 0.6B và Qwen3 4B Q4. Quadro T2000 chạy bước lập chỉ mục và sinh câu trả lời, còn truy xuất dùng dịch vụ embedding trên CPU. Số liệu dưới đây đo trên tám tệp và 36 câu nghiệm thu.

| Thời gian | 0.4 beta | Ứng viên |
| --- | ---: | ---: |
| Lập chỉ mục tám tài liệu | 364,05 giây | 519,60 giây |
| Hỏi đáp p50 | 13,38 giây | 14,83 giây |
| Hỏi đáp p95 | 20,38 giây | 25,86 giây |

Lần đo ứng viên bao gồm bước sinh từ khóa tiếng Anh và việc lập chỉ mục các đoạn bảng tính có thêm nhãn cột.

## Hồi quy và trạng thái phát hành

- Bộ mẫu kho tải lên đạt 20/20 truy xuất, 20/20 câu đúng kèm nguồn và 4/4 câu thiếu căn cứ. [Kết quả bộ mẫu](../data/v05-synthetic-regression.json)
- FastAPI đạt 39/40 ở top 5 với `auto` và 10/10 câu ngoài phạm vi. Xếp hạng từng câu của cả bốn chiến lược khớp bản 0.4. Chạy lại các ví dụ Python đã duyệt cho kết quả 9/10. Ca `c31` tiếp tục ẩn ví dụ sau khi xác minh. [Truy xuất FastAPI](../data/v05-fastapi-regression.json) · [Ca ngoài phạm vi](../data/v05-fastapi-scope.json)
- 63 test chính và 16 test Gradio/tải lên qua ở hai môi trường riêng.

Kết quả hiện được giữ ở trạng thái ứng viên. Đợt nghiệm thu độc lập tiếp theo cần dành riêng tài liệu và câu hỏi mới sau khi đội phát triển đã xem kết quả chi tiết của bộ này.
