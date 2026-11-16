# Decision log

Các mặc định trích từ plan không thay thế quyết định chốt phiên bản/tài nguyên của team. Baseline local được ghi dưới đây; team/Dataproc freeze vẫn cần review và evidence riêng.

| ID | Ngày | Vấn đề / lựa chọn | Owner | Người review | Evidence / issue | Trạng thái |
|---|---|---|---|---|---|---|
| ENV-001 | 2026-11-02 | Setup local Python 3.11.14 / Java 11.0.29 / Spark 3.5.3, Cloud CLI 591.0.0, Git/Docker dùng bản tương thích có sẵn | Setup ban đầu, M1 tiếp nhận quản lý | M2/M3 chưa review | `docs/person1/setup/local_setup_result.md`, `configs/toolchain.lock.json` | Local verified; team/cloud pending |
| DATA-001 | 2026-11-11 | M1 xác nhận Silver fields/types, UTC, derived sessions và study-window compatibility cho analytics; đóng gói snapshot config đúng checksum để bàn giao run cũ | M1 technical review, AI-assisted | M3 consumer acknowledgement và independent PR review pending | `docs/person1/ingestion/silver_m3_handoff.md`, `docs/person1/evidence/silver-m3-handoff.json` | Producer verified; business/cloud/consumer acceptance pending |
| SCOPE-001 | 2026-11-13 | Theo người dùng xác nhận yêu cầu giảng viên: hiện chạy local; cloud chỉ cần sample đủ minh chứng, không cần 100% CSV. Ưu tiên small path thật và validation/retry; không tự chạy ~1M/full-source trước demo sample | Người dùng xác nhận scope; M1 ghi nhận | Không tự suy ra thêm quyết định IAM/budget/resource hoặc consumer approval | `README.md`, `docs/person1/ingestion/phase4_results.md` | Scope hiện hành; cloud chưa thực thi |

ENV-001 chọn runtime theo dòng Python/Java/Spark của target Dataproc 2.2 để giảm lệch local/cloud; không cài runtime lên host. Thay baseline bằng PR cập nhật lock/Dockerfile, build và chạy lại checks; trước milestone có thể quay về phiên bản file/image đã kiểm tra. BigQuery load route và quyền cloud chưa được quyết định ở entry này.

Khi thêm một dòng, ghi cả lý do chọn, config/contract/version bị ảnh hưởng, cách kiểm tra và rollback nếu áp dụng. Chỉ đổi trạng thái sang accepted khi có review/evidence thực tế.

Các quyết định cần chốt đầu tiên: lịch/availability/budget; project/region/resource names; runtime/image/locks; BigQuery load route; contract v1/fixtures; analytics definitions; ML protocol/final-test sealing; serving version/fallback/retention.
