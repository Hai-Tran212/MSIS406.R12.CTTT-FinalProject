**H02 hiện tại có dữ liệu hợp lệ và pipeline chạy đúng trong phạm vi đã kiểm tra. Vấn đề chính là số người thực sự được dùng để đánh giá mô hình quá ít.**

Bạn có thể hiểu theo ba ý sau.

**1. Có 567 users trong dữ liệu, nhưng chỉ 11 users đủ điều kiện đánh giá**

Bài toán hiện tại là: dựa vào hành vi trong tháng 10 để gợi ý những sản phẩm người dùng sẽ mua trong đầu tháng 11.

Vì vậy, một user cần có:

- Lịch sử train để mô hình biết đến họ.
- Purchase trong holdout.
- Ít nhất một sản phẩm mua thuộc candidate catalog được xây từ train.

H02 có **25 users mua hàng trong holdout**, nhưng sau các điều kiện trên, chỉ còn **11 evaluation users với 15 cặp user–sản phẩm mua hợp lệ**.

Các quy tắc này phù hợp với bài toán đã chọn. Tuy nhiên, cohort hiện tại cung cấp quá ít trường hợp đáp ứng chúng.

**2. Ít users khiến kết quả dễ bị chi phối bởi vài trường hợp**

Ví dụ, sau khi chạy, ALS có Recall tốt hơn popularity. Với chỉ 11 users, kết quả đó có thể chủ yếu đến từ hai hoặc ba users mà ALS gợi ý tốt.

Mỗi user chiếm khoảng **9,09% trọng số trong metric trung bình**. Vì vậy, vài trường hợp khác đi có thể khiến nhận xét “mô hình nào tốt hơn” thay đổi đáng kể.

Các metric vẫn tính được và mô tả đúng 11 users này. **Cơ sở để kết luận rộng hơn về chất lượng mô hình còn yếu.**

**3. Cohort nhỏ một phần vì giới hạn scoring hiện tại**

Code đang dự kiến sinh gợi ý cho **410 train users × 2.380 items = 975.800 pairs**, gần chạm cap 1 triệu.

Trong khi đó, chỉ 11 users tham gia đánh giá. Việc generation cho toàn bộ train users đang hạn chế khả năng mở rộng cohort. Đây là lý do mình đề xuất điều chỉnh generation scope của M2 song song với việc M1 mở rộng dữ liệu.

**Vấn đề này nghiêm trọng đến mức nào?**

| Khía cạnh | Mức ảnh hưởng hiện tại |
|---|---|
| Tính đúng của dữ liệu và preparation | Các kiểm tra đã thực hiện đều PASS |
| Khả năng chạy workflow hiện tại | Đạt các guard kỹ thuật |
| Độ vững của kết luận so sánh mô hình | **Đáng lo nếu dùng làm kết quả chính** |
| Công sức về sau | Có thể phải chạy lại model, bảng và biểu đồ nếu đổi cohort muộn |

**Chưa có dấu hiệu cho thấy project bị hỏng hoặc phải làm lại từ đầu.** Rủi ro lớn nhất là chốt một kết luận thực nghiệm yếu, hoặc viết kết quả quá sớm rồi phải sửa nhiều phần.

Hiện chúng ta chưa train model, nên xử lý vấn đề này lúc này khá thuận lợi. Các scripts EDA, preparation và kiểm tra vẫn dùng lại được. Bước cần làm là thống nhất cohort đánh giá phù hợp hơn cùng ngân sách chạy; **100–200 users mới là mục tiêu đề xuất, không phải con số tự động bảo đảm chất lượng.**