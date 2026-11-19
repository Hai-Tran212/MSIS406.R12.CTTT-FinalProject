# Person 1 — Platform và Data

Điểm bắt đầu cho tài liệu M1. Runtime, Phase 0–1 và **Phase 2 local** đã có
evidence: Spark Silver/quarantine, mẫu thật và package rehearsal. Phase 3 có
runner/retry và lifecycle tests local. Contract chờ consumer review;
GCS/Dataproc thật và full-source chưa được xác nhận.

Theo SCOPE-001 ngày 13/11, ưu tiên sample local với module thật; không cần xử lý
100% CSV trên cloud hoặc chạy ~1M trước demo. Phần code/kiểm chứng độc lập của
M1 cho Phase 4 được ghi riêng, không thay consumer acceptance M2/M3.

| Category | Đọc khi nào? | Tài liệu |
|---|---|---|
| Setup | Xem kết quả setup máy đã kiểm tra | [Local setup result](setup/local_setup_result.md) |
| Setup — dependencies/editor | Cài requirements và sửa unresolved imports | [Dependency recheck](setup/dependencies.md) |
| Setup — GCS lần đầu | Tự tạo project/bucket, login CLI/ADC, thử immutable upload và read-back | [GCS setup](setup/gcs_setup.md) |
| Ingestion — cách chạy | Chạy health check/profiling và hiểu parser/rules/exit codes | [Runbook](ingestion/runbook.md) |
| Ingestion — kết quả | Xem số liệu, đối chiếu Phase 0 và độ phủ mẫu | [Phase 0 results](ingestion/phase0_results.md) |
| Contract/fixture — kết quả | Schema, expected Silver/quarantine, validator và phần chưa kiểm tra | [Phase 1 results](ingestion/phase1_results.md), [data contract](../../configs/data_contract.yaml) |
| Silver/sample — kết quả | Counts, công việc đã xong và vị trí mọi output local | [Phase 2 results](ingestion/phase2_results.md) |
| Runner/retry — kết quả | Stage order, reuse, cleanup tests và summaries local | [Phase 3 results](ingestion/phase3_results.md) |
| Silver → M3 — handoff | Archive local, config snapshot, review fields M1 và cách nhận/validate | [Handoff record](ingestion/silver_m3_handoff.md) |
| Phase 4 — phần M1 local | Bronze handoff, serving retry và sample repeatability | [Phase 4 M1 results](ingestion/phase4_results.md) |
| New plan — M1-01/H01 | Source/config inventory, protocol/guards và direct CLI fixture replay | [H01 local verification](ingestion/h01_local_acceptance.md) |
| New plan — M1-02/M1-03/H02 | Versioned cohort/Silver, readiness, coverage và portable data handoff | [H02 cohort/Silver handoff](ingestion/h02_cohort_handoff.md) |
| New plan — H02 expanded cohort | Policy/budget v4 và kết quả thực với preflight eval-only | [Declaration](ingestion/h02_v4_cohort_handoff.md), [Results](ingestion/h02_v4_results.md) |
| New plan — M1-05/06/07/08 | Inventory v5, H04/ack và phần report data/environment sẵn để M3 ghép; v3 giữ làm lịch sử | [Preparation theo category](preparation/README.md) |
| Lịch sử — M1-04 v3 | Chuỗi lệnh đã chuẩn bị trước mở rộng/eval-only | [V3 local path](ingestion/m104_local_path.md) |
| Evidence | Kiểm tra output JSON hiện tại hoặc lịch sử | [Danh mục bên dưới](#evidence) |

```text
docs/person1/
├── README.md
├── setup/
│   ├── local_setup_result.md
│   └── dependencies.md
├── ingestion/
│   ├── runbook.md
│   ├── phase0_results.md
│   ├── phase1_results.md
│   ├── phase2_results.md
│   └── phase3_results.md
└── evidence/
    ├── phase0-profile.json
    ├── phase1-validation.json
    ├── phase2-validation.json
    ├── phase3-validation.json
    └── archive/
        ├── phase0-source-profile.json
        └── phase0-data-health.json
```

Runbook giữ lệnh chạy và chính sách kiểm tra. Trang results giữ số liệu và
diễn giải của lần chạy. JSON evidence được giữ nguyên nội dung khi tổ chức
lại thư mục; các bản cũ chuyển vào archive.
Source profile hiện tại dùng chung `evidence/phase0-profile.json` cho mọi
cách chạy pip/uv/Docker. Các công cụ này không tạo loại artifact riêng.

## Evidence

| Trạng thái | Artifact | Phạm vi |
|---|---|---|
| **Hiện tại — v3** | [phase0-profile.json](evidence/phase0-profile.json) | Health check + descriptive profiling, 10.000 records/file; source hash tắt; checksum của mẫu được ghi riêng |
| **Phase 1** | [phase1-validation.json](evidence/phase1-validation.json) | Synthetic fixture: 40 raw = 18 Silver + 2 duplicates + 20 quarantine; validator local |
| **Phase 2 local** | [phase2-validation.json](evidence/phase2-validation.json) | 20.000 raw → 19.996 Silver; ML 1.828 events/509 users; 76 Docker tests, zip/config rehearsal |
| **Phase 3 local** | [phase3-validation.json](evidence/phase3-validation.json) | Order/failure/retry/reuse; lifecycle mock; real Silver fixture với hai consumers tổng hợp |
| **Silver → M3 local** | [silver-m3-handoff.json](evidence/silver-m3-handoff.json) | Exact config snapshot; archive checksum; Spark read-back 19.996 Silver; M3 acknowledgement pending |
| **Phase 4 — M1 local** | [phase4-m1-local.json](evidence/phase4-m1-local.json) | 134 tests; Silver/history repeatability; M2 input validator; ML/serving retry markers; business end-to-end pending |
| **New plan — M1-01/H01** | [h01-m1-local-acceptance.json](evidence/h01-m1-local-acceptance.json) | Exact M2 archive/configs; M1 direct CLI fixture replay, owner validators và 9-table read-back; H02/M3 review riêng |
| **New plan — M1-02/M1-03/H02** | [h02-cohort-validation.json](evidence/h02-cohort-validation.json) | Versioned full-history cohort/retention, Silver reconciliation, exact M2 readiness và portable data/lineage; consumer review riêng |
| **New plan — H02 expanded v4/v5** | [h02-expanded-cohort-20261118.json](evidence/h02-expanded-cohort-20261118.json) | V4 đạt 134 eval users nhưng vượt cap; v5 giữ history, 78 users/872.664 pairs; 365 tests và clean receiver readiness pass |
| Lịch sử — v2 | [phase0-data-health.json](evidence/archive/phase0-data-health.json) | Health check trước khi bổ sung descriptive statistics |
| Lịch sử — v1 | [phase0-source-profile.json](evidence/archive/phase0-source-profile.json) | Profile ban đầu và source checksums đã tính trong lần chạy cũ |

## Tài liệu dùng chung

- [Setup runtime](../team_setup.md), [baseline versions](../environment.lock.md).
- [Hồ sơ xác nhận M1](../setup_verification/member_1.md) theo mẫu chung của team.
- [Contract bàn giao](../../contracts/README.md), [fixture](../../tests/fixtures/README.md).
- [Danh mục tài liệu cả dự án](../README.md).

Personal plan trong `.personal/` tiếp tục là tài liệu local được Git ignore;
code và tài liệu versioned không phụ thuộc vào việc file đó có trong clone.
