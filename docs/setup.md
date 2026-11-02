# Bắt đầu setup

Hướng dẫn cài đặt duy nhất là [setup theo category và từng tech/tool](team_setup.md): kiểm tra hiện có/version → cài phần thiếu → xác nhận kết quả.

1. Chuẩn bị Git và Docker/Compose theo Category A.
2. Clone đúng repo, mở thư mục chứa `compose.yaml` theo Category B.
3. Chạy `scripts/setup_team.ps1` theo Category F; script tạo `.env` nếu thiếu và chạy toàn bộ checks môi trường. Category C–E hướng dẫn check/setup từng tool khi cần; không phải ba bộ runtime riêng theo role.
4. Tạo nhánh role (`m1/setup`, `m2/setup` hoặc `m3/setup`), điền hồ sơ của mình trong `setup_verification/` và gửi PR review.

Đọc [structure](project_structure.md) để hiểu vị trí file, [checklist đồng bộ](team_sync.md) để biết trách nhiệm chung và [phân vai](role_setup.md) trước khi bổ sung công cụ chuyên môn.

Hướng dẫn thao tác được giữ tại `team_setup.md`; file này không duy trì bản sao các lệnh cài đặt.
