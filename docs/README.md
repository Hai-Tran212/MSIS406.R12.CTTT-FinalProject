# Tài liệu dự án

Chọn nhóm tài liệu theo việc đang làm:

| Nhóm | Tài liệu |
|---|---|
| M2/M3 — bản ML hiện hành: 4 phương pháp + E2 | [M2 manuscript](ml/four_method_comparison_20261120.md), [report M3 đã rà ML](ml/m3_report_draft_20261119.md), [review và evidence — 24/11](ml/report_review_20261124.md) |
| Lịch sử M2 — 3 phương pháp | [English Methods/Results/Limitations](ml/three_method_comparison_20261120.md) · [H03/H04 History + Popularity](ml/history_popularity_v5_20261120.md) — 20/11/2026 |
| Lịch sử M2 — baseline report section | [Methods, Results and Limitations in English, with verified examples and M3 integration notes — 19/11/2026](ml/baseline_methods_results_limitations_20261119.md) |
| M2 H03 v5 baseline | [ALS/popularity results, verified outputs, H03/H04 delivery and M1/M3 next gates — 19/11/2026](ml/h03_v5_baseline_20261119.md) |
| M1 H04 extension / owner status | [Replay riêng phương pháp thêm](person1/preparation/reproduction/h04_history_popularity_20261120.md), [receive/ACK follow-up](person1/evidence/h03-h04-history-review-20261120.json) |
| M1 → M2 phương pháp bổ sung | [Weighted User History + Popularity: semantics, guards, tests và direct CLIs](ml/history_popularity.md) |
| M2 → M1/M3 H02 review | [Kết quả kiểm chứng, đề xuất cohort trước comparison và hai tin nhắn bàn giao — 17/11/2026](ml/h02_review_handoff_20261117.md) |
| M2 H02 EDA / preparation | [Real development cohort EDA, figures, verified preparation outputs and measured runtimes — 17/11/2026](ml/h02_eda_preparation_20261117.md) |
| M2 eval-only comparison | [Generation scope, resource preflight và bàn giao cohort mới](ml/eval_only_generation.md) |
| Bắt đầu và cài đặt | [Quick start](setup.md), [setup theo công cụ](team_setup.md), [setup theo role](role_setup.md) |
| Runtime và cấu trúc | [Environment lock](environment.lock.md), [cấu trúc repo](project_structure.md) |
| Quy trình team | [Repository/Git](repository_setup.md), [đồng bộ team](team_sync.md), [mẫu bàn giao](handoff_template.md) |
| Agent và harness | [Ownership, setup, verification và worktree](agent_workflow.md), [hướng dẫn cho agent](../AGENTS.md) |
| Quyết định và cloud | [Decision log](decision_log.md), [access matrix](access_matrix.md), [milestones](milestones.yaml) |
| Công việc M1 | **[Person 1 — setup, ingestion, evidence](person1/README.md)**; [dependencies/editor](person1/setup/dependencies.md) |
| Công việc M2 | [M02 — ML protocol/fixture](ml/protocol.md), [Spark preparation](ml/preparation.md), [popularity/evaluator](ml/popularity.md), [ALS local](ml/als.md), [blockwise exact scorer](ml/block_scoring.md), [M2 → M3 export](ml/serving_export.md), [runner integration](ml/runner_integration.md) |
| M2 H01 local | [Code/config, protocol, resource guards và commands comparison không phụ thuộc serving](ml/h01_local_handoff.md) |
| Analytics/serving M3 | [Contract](../configs/analytics.yaml), [RFM/funnel local](../src/analytics/rfm.py), [serving store local](../src/serving/store.py); real-data/cloud/consumer acceptance còn pending |
| M2 verification | [GCS/Dataproc route và điểm chờ upstream](ml/remote_io.md), [clean clone, reproducibility và bounded synthetic benchmark](ml/local_readiness.md), [consumer M2 → M3 local](ml/serving_consumer.md); live cloud pending |
| Xác nhận setup chung | [M1](setup_verification/member_1.md), [M2](setup_verification/member_2.md), [M3](setup_verification/member_3.md) |

Tài liệu hướng dẫn và quy ước dùng chung nằm ở `docs/`. Hướng dẫn vận hành,
kết quả thực tế và evidence riêng của M1 nằm ở `docs/person1/`. Các hồ sơ
`setup_verification/` giữ chung một mẫu cho cả ba thành viên.

Contract/schema bàn giao nằm trong [contracts](../contracts/README.md);
fixture tổng hợp nằm trong [tests/fixtures](../tests/fixtures/README.md).
Raw data và output local nằm ngoài tài liệu versioned.

## ItemKNN extension — 20 November 2026

| Contribution | Documents |
|---|---|
| M2 ItemKNN + four-method report | [Technical handoff](ml/item_knn_v5_20261120.md), [English manuscript](ml/four_method_comparison_20261120.md), [fixed specification](ml/item_knn_specification.md) |

## E2 local preparation experiment — 22 November 2026

| Contribution | Documents |
|---|---|
| M2 fixed-workload local concurrency measurements | [M2 → M3 handoff](ml/e2_m2_to_m3_handoff_20261122.md), [English results and limitations](ml/e2_preparation_results_20261122.md), [frozen protocol](ml/e2_preparation_protocol_20261121.md), [per-run evidence](ml/evidence/e2_preparation_threads_20261122.json) |

## M2-06 owner acceptance — 23 November 2026

| Contribution | Documents |
|---|---|
| Accepted canonical M3 History 07 and ItemKNN 04 replays | [M2 owner ACK](ml/evidence/m2_added_methods_acknowledgement_20261123.md), [receipt identities and independent checks](ml/evidence/m2_added_methods_acknowledgement_20261123.json); team closure and final narrative review remain separate |
