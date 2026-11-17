M1 ơi, mình gửi kết quả kiểm tra H02 v3 và đề xuất chốt lại cohort trước comparison chính thức.

H02 đã PASS kiểm tra manifests/checksums, lineage, EDA và preparation trên máy M2. Đã có 3.017 interactions, 410 train users, 2.380 candidate items, nhưng chỉ 11 evaluation users / 15 eligible purchase pairs. Mình chưa fit model.

Mình đề xuất giữ v3 làm evidence kỹ thuật và mở rộng cohort trước khi lấy comparison làm kết quả chính. Mục tiêu ban đầu để cả nhóm bàn là 100–200 eligible users; đây chưa phải ngưỡng thống kê hay tiêu chí đã được duyệt. Quay lại v2 vẫn có 11 users nên chưa giải quyết được.

Phần M2 sẽ phụ trách thay đổi generation: vẫn train toàn bộ interactions nhưng chỉ sinh predictions cho toàn bộ frozen evaluation users, kèm guards/receipts/tests. Thay đổi này chưa implement.

Nhờ M1 cùng M3 chốt tiêu chí population/coverage, policy cohort mới, ngân sách và thời gian dự kiến trước lần quét nguồn tiếp theo. Cần giữ complete user history, không chọn theo model quality hoặc label thuận lợi; bàn giao Silver thật kèm manifests/config/checksums/profile và cold/excluded counts.

Gói đính kèm có artifacts thực và hướng dẫn kiểm tra. Các file mới của M2 chưa push nên cần tải gói này. Nhờ xác nhận đã nhận và phản hồi phương án cohort cùng dependency đang vướng.
