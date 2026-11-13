# Phase 4 — phần M1 cho sample local

Ngày: **13/11/2026**, Asia/Saigon. **Phần độc lập M1 đã kiểm chứng local**;
Phase 4 end-to-end với business stages M2/M3 vẫn pending. Scope theo SCOPE-001:
sample đủ minh chứng, không tự chạy/upload toàn CSV hoặc dùng ~1M làm gate demo.
Không có resource/cloud job trong lần kiểm tra này.

## Phần M1 đã hoàn thiện

| Việc | Kết quả |
|---|---|
| Bronze manifest → Silver | Đưa bản sửa M1 từ `a34ae35` vào nhánh này: nhận `source` hoặc `output_checksums`, đối chiếu đủ URI/checksum/bytes, bỏ qua upload metadata ngoài identity. Mismatch/thiếu source fail trước output |
| Local orchestration | Giữ ba stages hiện có, thêm optional `serving` sau accepted ML; không thêm scheduler/DAG/dependency |
| Branches và gate | Silver fail chặn downstream; analytics fail vẫn thử ML và serving nếu ML đạt; serving fail làm overall run fail |
| Retry load | Retry serving dùng attempt mới và exact ML manifest cũ; Silver/analytics/ML hợp lệ được reuse qua checksums và owner validators |
| Sample và traceability | Tạo selection mới từ hai CSV prefix nhỏ đã có, với config hiện tại; source zip/runner/driver checksums và immutable per-attempt configs được giữ trong evidence |
| Repeatability | Hai lần Silver có cùng counts và toàn bộ row values, fingerprints, derived sessions/date partitions; hai ML history samples giống nhau theo so sánh hai chiều |
| M1 review input M2 | Trích riêng logic `validate_silver` từ M2 commit `6edb4b6d760707b96fc5dfd623f8458ffe0d7470` và chạy trên sample thật: schema/values/UTC/session/fingerprint đạt. Không chạy preparation/train/evaluation hoặc đổi protocol M2 |
| Handoff mới | Archive local đủ references, config hiện tại và Parquet, builder/validator đạt; không đổi archive/handoff cũ của 11/11 |

Optional serving hiện chỉ hỗ trợ `execution: local`; Dataproc mode có serving
bị từ chối trước I/O. Cloud lifecycle cũ và config mặc định ba fixture stages
giữ nguyên. M3 cung cấp CLI/validator phục vụ serving thật; M1 chỉ điều phối.

## Số liệu thật và rehearsal

Input là 10.000 records đầu mỗi CSV sample đã chọn ở Phase 2, tổng khoảng
2,68 MB. Không mở/hash hai raw source nhiều GB trong lần kiểm chứng này.

| Count | Giá trị |
|---|---:|
| Raw input | 20.000 |
| Silver | 19.996 |
| Duplicates removed | 4 |
| Quarantine | 0 |
| ML history sample events / users, cả hai attempts | 1.828 / 509 |

Study window **[2019-10-01, 2019-12-01) UTC**; dữ liệu chỉ phủ 01/10 và 01/11.
User history được giữ trong declared Silver snapshot, không phải full-source
history. Schema/value compatibility không tự chứng minh đủ warm evaluation
users hoặc chất lượng ML; consumer M2 vẫn phải kiểm tra development eligibility.

Rehearsal sau dùng **Silver Spark thật**, còn analytics/ML/serving là marker
commands. Nó kiểm tra trình tự, provenance và retry; không có model được train
hoặc Firestore được load và không được gọi là business end-to-end.

| Attempt | Silver | Analytics marker | ML marker | Serving marker | Overall |
|---|---|---|---|---|---|
| `01` | completed | completed | failed cố ý | blocked | failed |
| `02` | reused | reused | completed | failed cố ý | failed |
| `03` | reused | reused | reused | completed | completed, rehearsal scope |

Accepted manifests cũ còn đúng bytes/checksum; attempt `03` không có command
logs mới của Silver/analytics/ML. Owner validators vẫn chạy lại khi reuse.
So sánh repeatability dùng row values hai chiều; không yêu cầu Parquet part
filenames/checksums giữa các attempts phải giống nhau.

## Checks đã chạy

- `docker compose run --rm -T dev pytest -q -p no:cacheprovider tests`:
  **134 passed** trong 191,80 giây; bao gồm Spark, Bronze manifest và serving cases.
- Windows: **6 serving tests passed**, **3 input-mismatch tests passed**.
- Black/Flake8 trên 5 Python files thay đổi: **PASS**.
- Rehearsal sample, Silver repeatability, history preservation/repeatability,
  owner M2 Silver input validator và archive builder: **PASS**.
- Repository links/structure và `git diff --check`: **PASS** ở bước kiểm tra cuối.

Các script rehearsal một lần và logs nằm trong `artifacts/phase4-local/`,
không thêm framework/runtime service. [Runbook](runbook.md#phase-4--phần-m1-cho-sample-local)
giữ lệnh tái lập producer và giao diện serving/retry.

## Artifacts và identity

Paths tính từ repo root; data/package/logs/archive tiếp tục được Git ignore:

| Artifact | Path |
|---|---|
| Evidence versioned | [phase4-m1-local.json](../evidence/phase4-m1-local.json) |
| Current source/config/lock package | `artifacts/phase4-local/package/` |
| Input selection | `artifacts/phase4-local/input/run_id=phase4-local-input/stage=etl_sample/attempt_id=01/` |
| Accepted Silver | `artifacts/phase4-local/runs/run_id=phase4-local-sample/stage=bronze_to_silver/attempt_id=01/` |
| Silver comparison run | `artifacts/phase4-local/comparison/run_id=phase4-local-reproduce/stage=bronze_to_silver/attempt_id=01/` |
| ML history sample attempts | `artifacts/phase4-local/samples/run_id=phase4-local-history/stage=ml_sample/attempt_id=01/` và `02/` |
| Pipeline summaries/logs | `artifacts/phase4-local/runs/run_id=phase4-local-sample/stage=pipeline/attempt_id=01/`, `02/`, `03/` |
| Immutable pipeline configs | `artifacts/phase4-local/rehearsal-01.yaml`, `rehearsal-02.yaml`, `rehearsal-03.yaml` |
| New handoff archive | `artifacts/handoffs/silver-m1-local-20261113/silver-handoff.zip` |
| JUnit | `artifacts/phase4-local/tests-docker.xml` |

Archive: **2.089.550 bytes**, 17 files, SHA-256
`a5abc9d5a8635bf2554823cbdf0b750720c308eba7a381f640f24eeeebbbe35b`.
M2/M3 cần nhận riêng archive, giải nén vào root riêng và dùng exact completed
manifest; pull code không tải datasets. Chưa ghi nhận transfer/acknowledgement.

Base HEAD lúc chạy: `53c84dc3f06a7e9a5d176ba32d983baf1daaa252`; code tại thời điểm
kiểm chứng chưa commit nên không được SHA này đại diện. Source zip SHA-256
`ef50714db7b5be2cd32c9c5d1798c7b8e8c7961fd54392b64ff84e74ca6c1416`
và runner/driver/marker checksums trong evidence xác định bytes dùng để kiểm tra.
Local commands import từ checkout; checksum attachment không chứng minh chạy
zip trên cloud workers. Fresh-clone reproduction sau commit vẫn là việc riêng.

## Những việc chưa đóng

| Input / phần việc còn lại | Owner |
|---|---|
| Đưa ML adapter/config/validator vào checkout tích hợp và xác nhận sample development | M2 + M1 tích hợp |
| Analytics CLI/shared manifest/validator; attempt analytics độc lập Silver | M3 |
| Serving local/emulator client, CLI, validator và acceptance trên ML export thật | M3 |
| K (hiện M2=10, M3=3), cùng model version/fallback và served-user scope | M2 + M3 |
| Chốt config command/validator thật, chạy small business path và retry thật | M1, sau các handoffs trên |

M1 chưa publish config giả với validator/entry point M3 chưa có và chưa thay
nghiệp vụ M2/M3. Review trên input Silver chỉ là producer compatibility;
không tự đánh dấu protocol/export/consumer acceptance hoặc Phase 4 hoàn thành.
Cloud/IAM/billing và scale lớn không chặn local work ở scope hiện hành.

AI hỗ trợ code/tests và evidence/tài liệu. Các pass/counts phía trên đến từ
lệnh đã thực thi; giới hạn marker consumers và trạng thái code lúc kiểm chứng
được ghi riêng.
