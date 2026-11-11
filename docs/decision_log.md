# Decision log

Các mặc định trích từ plan không thay thế quyết định chốt phiên bản/tài nguyên của team. Baseline local được ghi dưới đây; team/Dataproc freeze vẫn cần review và evidence riêng.

| ID | Ngày | Vấn đề / lựa chọn | Owner | Người review | Evidence / issue | Trạng thái |
|---|---|---|---|---|---|---|
| ENV-001 | 2026-11-02 | Setup local Python 3.11.14 / Java 11.0.29 / Spark 3.5.3, Cloud CLI 591.0.0, Git/Docker dùng bản tương thích có sẵn | Setup ban đầu, M1 tiếp nhận quản lý | M2/M3 chưa review | `docs/person1/setup/local_setup_result.md`, `configs/toolchain.lock.json` | Local verified; team/cloud pending |
| ML-001 | 2026-11-06 | Đề xuất baseline-only, purchase/K=10, weights 1/3/5/0, development và final windows riêng; seal metadata, fixture/expected độc lập | M2 | M1 compatibility / M3 semantics chưa review | [Protocol và review scope](ml/protocol.md), `configs/evaluation_protocol.yaml` | Draft; chờ consumer review và accepted real input |
| ML-002 | 2026-11-06 | Đề xuất popularity score bằng tổng train preference; tie theo raw product ID, evaluator chung giữ frozen population và repeat purchases | M2 | M1 input / M3 semantics chưa review | [Baseline/evaluator](ml/popularity.md), `configs/popularity.yaml` | Draft; synthetic verified, real-data/consumer acceptance pending |
| ML-003 | 2026-11-06 | Đề xuất implicit ALS baseline cố định; bounded exact scoring giữ raw-ID ties tại K; save/load trước shared evaluation và popularity comparison | M2 | M1 input / M3 semantics chưa review | [ALS local](ml/als.md), `configs/als.yaml` | Draft; local tests, real-data/scale/consumer acceptance separate |
| ML-004 | 2026-11-07 | Đề xuất raw-ID export cho all train users, global popularity fallback cùng content-bound development version; incomplete predictions fail export, consumer checks không cần training inputs | M2 | M3 schema/fallback chưa review | [M2 → M3 fixture/handoff](ml/serving_export.md), `configs/serving_export.yaml` | Draft; fixture-local implementation, consumer acceptance pending |
| ML-005 | 2026-11-07 | Thêm outer ML adapter giữ shared runner metadata và ba child receipts trong cùng attempt; code Silver/ML thật trên development fixture, analytics placeholder | M2 | M1 runner / M3 export chưa review | [Runner integration](ml/runner_integration.md), `configs/pipeline_ml_local.yaml` | Local fixture integration; real-data/cloud và consumer acceptance separate |
| ML-006 | 2026-11-11 | Đề xuất explicit GCS development I/O, graph config trong immutable bundle, create-only attempts và durable config identities qua runner | M2 | M1 shared I/O/config/package / M3 export chưa review | [Remote I/O, tests và handoff](ml/remote_io.md) | Transport-mocked verification; real GCS/Dataproc smoke pending |
| DATA-001 | 2026-11-11 | M1 xác nhận Silver fields/types, UTC, derived sessions và study-window compatibility cho analytics; đóng gói snapshot config đúng checksum để bàn giao run cũ | M1 technical review, AI-assisted | M3 consumer acknowledgement và independent PR review pending | `docs/person1/ingestion/silver_m3_handoff.md`, `docs/person1/evidence/silver-m3-handoff.json` | Producer verified; business/cloud/consumer acceptance pending |

ENV-001 chọn runtime theo dòng Python/Java/Spark của target Dataproc 2.2 để giảm lệch local/cloud; không cài runtime lên host. Thay baseline bằng PR cập nhật lock/Dockerfile, build và chạy lại checks; trước milestone có thể quay về phiên bản file/image đã kiểm tra. BigQuery load route và quyền cloud chưa được quyết định ở entry này.

Khi thêm một dòng, ghi cả lý do chọn, config/contract/version bị ảnh hưởng, cách kiểm tra và rollback nếu áp dụng. Chỉ đổi trạng thái sang accepted khi có review/evidence thực tế.

Các quyết định cần chốt đầu tiên: lịch/availability/budget; project/region/resource names; runtime/image/locks; BigQuery load route; contract v1/fixtures; analytics definitions; ML protocol/final-test sealing; serving version/fallback/retention.
