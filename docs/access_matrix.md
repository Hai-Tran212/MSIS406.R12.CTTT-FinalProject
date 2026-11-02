# Tài khoản, resource chung và quyền theo role

Status: **chưa cấu hình / chưa kiểm tra**. Giá trị resource chung nằm trong `configs/project.yaml`; tài khoản đăng nhập và credential là riêng từng người.

| Role | Phạm vi theo plan | Kiểm tra khi triển khai | Trạng thái |
|---|---|---|---|
| M1 | GCS Bronze/Silver/quarantine, Dataproc lifecycle | Đọc/ghi prefix được cấp, chạy job và cleanup đúng resource team | Chưa kiểm tra |
| M2 | Đọc Silver, ghi ML artifacts; backup runbook | Đọc manifest/Silver, ghi ML prefix, diễn tập runbook của M1 | Chưa kiểm tra |
| M3 | Đọc Silver, BigQuery, Firestore dev, Billing export | Đọc/ghi đúng dataset/namespace, đọc billing evidence | Chưa kiểm tra |

M1/M3 chọn IAM role cụ thể theo tài nguyên thật và quyền tối thiểu, không cấp toàn project chỉ vì thuận tiện. Mỗi người dùng tài khoản riêng; không chia sẻ ADC, service-account JSON hoặc credential cache.

Trước cloud run, M1/M3 cần ghi evidence project/billing, region phù hợp giữa các dịch vụ, budget alert, Billing export và cleanup trigger. Không đánh dấu thành công chỉ vì đã điền tên resource.

Evidence đã loại bỏ token/email/đường dẫn cá nhân được ghi trong setup record. Lỗi quyền ghi thành issue có owner và ETA; không dùng tài khoản của thành viên khác để vượt lỗi.
