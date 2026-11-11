# Tài liệu dự án

Chọn nhóm tài liệu theo việc đang làm:

| Nhóm | Tài liệu |
|---|---|
| Bắt đầu và cài đặt | [Quick start](setup.md), [setup theo công cụ](team_setup.md), [setup theo role](role_setup.md) |
| Runtime và cấu trúc | [Environment lock](environment.lock.md), [cấu trúc repo](project_structure.md) |
| Quy trình team | [Repository/Git](repository_setup.md), [đồng bộ team](team_sync.md), [mẫu bàn giao](handoff_template.md) |
| Agent và harness | [Ownership, setup, verification và worktree](agent_workflow.md), [hướng dẫn cho agent](../AGENTS.md) |
| Quyết định và cloud | [Decision log](decision_log.md), [access matrix](access_matrix.md), [milestones](milestones.yaml) |
| Công việc M1 | **[Person 1 — setup, ingestion, evidence](person1/README.md)**; [dependencies/editor](person1/setup/dependencies.md) |
| Công việc M2 | [M02 — ML protocol/fixture](ml/protocol.md), [Spark preparation](ml/preparation.md), [popularity/evaluator](ml/popularity.md), [ALS local](ml/als.md), [M2 → M3 export](ml/serving_export.md), [runner integration](ml/runner_integration.md) |
| Analytics draft M3 | [Contract draft](../configs/analytics.yaml), [M2 review schema/session/RFM/funnel](ml/m3_analytics_review.md); chưa có analytics implementation/acceptance |
| M2 verification | [GCS/Dataproc route và điểm chờ upstream](ml/remote_io.md), [clean clone, reproducibility và bounded synthetic benchmark](ml/local_readiness.md), [consumer M2 → M3 local](ml/serving_consumer.md); live cloud pending |
| Xác nhận setup chung | [M1](setup_verification/member_1.md), [M2](setup_verification/member_2.md), [M3](setup_verification/member_3.md) |

Tài liệu hướng dẫn và quy ước dùng chung nằm ở `docs/`. Hướng dẫn vận hành,
kết quả thực tế và evidence riêng của M1 nằm ở `docs/person1/`. Các hồ sơ
`setup_verification/` giữ chung một mẫu cho cả ba thành viên.

Contract/schema bàn giao nằm trong [contracts](../contracts/README.md);
fixture tổng hợp nằm trong [tests/fixtures](../tests/fixtures/README.md).
Raw data và output local nằm ngoài tài liệu versioned.
