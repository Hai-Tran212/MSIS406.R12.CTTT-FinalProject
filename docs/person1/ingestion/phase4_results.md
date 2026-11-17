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

## Kiểm chứng cohort trên CSV thật — 16/11/2026

Đã chạy `ingestion.build_samples --mode cohort` với `configs/cohort.yaml` trên
hai source gốc `data/raw/2019-Oct.csv` và `data/raw/2019-Nov.csv`, tổng
**14.675.375.250 bytes**. Quét toàn file local để lấy đủ history của users đã
chọn trong **[2019-10-01, 2019-11-15) UTC**; không chọn theo purchase labels.
Policy cố định: `pmod(xxhash64(canonical_BIGINT_user_as_string), 100000) = 0`.
Không đổi buckets, windows hoặc guards sau khi xem kết quả.

| Kiểm tra | Kết quả thật |
|---|---:|
| Cohort raw events / users | 454 / 46 |
| Ngày có events / khoảng ngày | 41 / 01/10–14/11/2019 |
| Raw / Silver / duplicates / quarantine | 454 / 454 / 0 / 0 |
| Train / holdout events | 372 / 82 |
| Train users / items / interactions | 32 / 229 / 236 |
| Holdout purchases / distinct purchase pairs | 4 / 2 |
| Raw label users / excluded label users / eligible evaluation users | 2 / 1 / **1** |
| Eligible purchase pairs | 1 |
| Train-interaction guard | 236 <= 100.000 — đạt |
| Scoring toàn train users × train items | 7.328 <= 1.000.000 — đạt |
| Serving toàn train users theo cap M3 hiện tại | 32 > 20 — chưa đạt |

CSV cohort đã qua kiểm tra count và multiset raw fields sau khi ghi/đọc lại.
Silver CLI đã kiểm tra schema/nulls, counts, fingerprint uniqueness, UTC date
partitions và reconciliation; `common.manifest` pass metadata/checksums.
Sau đó chạy **CLI thật `models.prepare_training_data`** từ snapshot M2 bất biến
commit `6edb4b6d760707b96fc5dfd623f8458ffe0d7470`, đặt riêng trong ignored
`artifacts/cohort-real-20261116/m2-owner/`, với `PYTHONPATH` trỏ snapshot này
trước `/workspace/src`. Preparation pass schema/values/read-back/checksums của
cả 5 tables và publish completed manifest. Không sửa source/config M2 hay merge
nhánh M2 vào M1.

**ML-ready trong phạm vi này**: Silver được M2 chấp nhận, có positive train
interactions và ít nhất một user đã biết trong train có purchase label hợp lệ
trong holdout, đồng thời workload nằm dưới guards hiện tại. Sample cũ có 0
evaluation users và 11.892.316 scoring pairs; cohort mới đạt hai điểm này với
history trải rộng hơn. Chỉ **1 evaluation user** đủ chứng minh đường chuẩn bị
dữ liệu hoạt động, chưa đủ đánh giá chất lượng hay tính đại diện. Chưa train
ALS/popularity, tính metric, export, chạy analytics/serving hoặc cloud.

Protocol M2 vẫn `pending_consumer_review`. Generation hiện là all-train users;
cap serving 20 và K M2=10/M3=3 vẫn cần owners thống nhất. Không thu nhỏ evaluation
population để né cap serving và không đánh dấu Phase 4 end-to-end completed.

Evidence mới: [cohort-real-validation.json](../evidence/cohort-real-validation.json).
Các manifests/output local:

- Selection: `data/samples/run_id=dev-cohort-real-20261116/stage=development_cohort/attempt_id=01/manifest.json`.
- Silver: `artifacts/cohort-real-20261116/runs/run_id=cohort-real-20261116/stage=bronze_to_silver/attempt_id=01/manifest.json`.
- Preparation: `artifacts/cohort-real-20261116/runs/run_id=cohort-real-20261116/stage=ml_preparation/attempt_id=01/manifest.json`.
- M1 source package: `artifacts/cohort-real-20261116/package/project.zip`.

M1 base commit là `37a08ae`; sampler/config chưa commit nên exact sampler và
package SHA-256 trong evidence mới xác định bytes đã chạy. M2 preparation dùng
code từ commit trên, không phải inspection script chưa được bàn giao trong
readiness JSON cũ. Source gốc giữ nguyên và kiểm tra size/mtime, chưa hash toàn
source; CSV cohort, Silver/ML Parquet và manifests có checksum.

Sampler đọc cả source November và parse timestamp ngoài window để loại khỏi
cohort; không được diễn giải là chưa đọc byte nào thuộc final-test source.
Không dùng final-test purchase labels để chọn user; Silver chỉ có development
events, và M2 preparation chỉ đọc development partitions (`final_test_data_read=false`
trong receipt của riêng stage M2). Lượt quét nguồn mất khoảng 33 phút; không
train trên toàn CSV hay đưa dữ liệu lên cloud.
