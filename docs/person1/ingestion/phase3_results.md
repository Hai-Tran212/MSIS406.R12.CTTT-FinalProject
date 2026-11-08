# Phase 3 — runner và kiểm chứng local

Ngày: **05/11/2026**, Asia/Saigon. Trạng thái: **đạt phần code/tests local**.
Không tạo tài nguyên GCP; billing và cloud smoke thật của Phase 2 còn pending.
Analytics/ML trong rehearsal là commands tổng hợp; chưa phải end-to-end với
code nghiệp vụ M2/M3 của Phase 4.

## Đã hoàn thành

| Requirement Phase 3 | Code và kết quả |
|---|---|
| Runner tuần tự dễ đọc | Một [script](../../../scripts/run_pipeline.py), một [config](../../../configs/pipeline.yaml), cố định Silver → analytics → ML |
| Silver là gate | Command/metadata/reconciliation/checksum/owner validator phải đạt trước hai consumers; Silver fail thì cả hai blocked |
| Hai nhánh độc lập | Analytics fail vẫn chạy ML; ML fail giữ analytics hợp lệ; bất kỳ nhánh Must fail làm run fail |
| Retry/reuse | Người chạy truyền summary cũ; chỉ reuse accepted stage khi code/contract/input/config/files/package/command và validator khớp; stage lỗi có attempt mới |
| Lifecycle/cleanup | Tạo một cluster, ownership token, labels, idle/max-age/timeout, finally cho success/failure/interruption; xóa một lần rồi kiểm tra absent; mới được test bằng mock |
| Summary truy vết | Exit code, lỗi, counts, duration, accepted manifest URI/SHA-256, cleanup và logs riêng; lỗi không publish run completed |
| Giữ phạm vi | Không thêm dependency, DAG, plugin, auto-retry hoặc business code ML/analytics/serving |

Mở rộng nhỏ trong `common.manifest` để tách shared metadata khỏi bốn ETL
counts riêng của M1, giữ validator M1 và CLI cũ. Runner dùng owner validators
cho các stage khác. Silver có optional config URI flags: đối chiếu config
driver đã phân phối với URI gốc trước publication, tránh manifest chứa basename
tạm trên Dataproc. Package helper copy thêm Silver driver; local CLI Phase 2
và schema/data rules giữ nguyên.

## Các kiểm tra đã chạy

- Docker: `pytest -q tests --junitxml=artifacts/phase3/tests-docker.xml` —
  **104 passed**, bao gồm regression Spark/Parquet và **27 runner cases**.
- Windows `.venv`: ingestion/contracts/infrastructure — **93 passed,
  1 skipped**. External SIGTERM trên Windows là force termination nên ca
  graceful SIGTERM được kiểm chứng trong Linux Docker; timeout và mock
  interruption/cleanup vẫn được kiểm tra trên Windows.
- Black/Flake8: **PASS**.
- Các ca: Silver failure/invalid manifest; analytics/ML failure độc lập;
  owner validator failure; retry chỉ ML; từ chối reuse khi đổi code, contract,
  config, input manifest, output, package hoặc validator; timeout và external
  SIGTERM; cleanup success/failure/interruption/partial create; không đụng
  cluster tồn tại của người khác; cluster biến mất bất thường và cleanup fail.
  Hai guards cuối từ chối cloud mode dùng local URI hoặc shared resources chưa
  cấu hình trước remote I/O. Resource cloud lấy từ config chung.
- Rehearsal dùng subprocess thật và lưu artifacts: success; Silver fail;
  ML fail ở `01` rồi **Silver/analytics reused, chỉ ML chạy `02`**. Hash
  accepted manifests cũ được kiểm tra còn nguyên.
- Ghép runner với **Silver Spark thật** trên hai CSV fixtures:
  **40 raw = 18 Silver + 2 duplicates + 20 quarantine**; consumers vẫn là fixture.

Một lần chạy timeout test đầu tiên đặt 1 giây đã bắt cả thời gian import Python
thay vì job ngủ; đã sửa thành 5 giây cho process khởi động và xác minh timeout
thực sự chặn ML đang ngủ. Bộ regression cuối phía trên đã pass.

## Output đã lưu

Tất cả paths bên dưới tính từ `bigdata_project/`:

| Output | Path |
|---|---|
| Runner + config dùng lại | `scripts/run_pipeline.py`, `configs/pipeline.yaml` |
| Fixtures/tests tự chạy | `tests/fixtures/pipeline_stage.py`, `pipeline_stage.yaml`, `tests/infrastructure/test_run_pipeline.py` |
| Input manifest synthetic | `artifacts/phase3-final/input_manifest.json` |
| Success, ba stage fixtures | `artifacts/phase3-final/runs/run_id=phase3-success/` |
| ML failure → retry | `artifacts/phase3-final/runs/run_id=phase3-retry/` — pipeline attempts `01` (failed) và `02` (completed); Silver/analytics accepted ở `01`, ML accepted ở `02` |
| Silver failure | `artifacts/phase3-final/runs/run_id=phase3-silver-failure/` |
| Real Spark Silver + fixture consumers | `artifacts/phase3-final/runs/run_id=phase3-real-silver/` — Silver/quarantine Parquet, stage manifests và pipeline summary |
| Summary/logs từng attempt | `<run-folder>/stage=pipeline/attempt_id=<id>/pipeline_summary.json`, `logs/` |
| Package source/config/lock | `artifacts/phase3/package/` — source zip, configs, common lock, smoke/Silver drivers và package manifest |
| Config variants để diễn tập lỗi | `artifacts/phase3-final/configs/` |
| Kết quả rehearsal gọn | `artifacts/phase3-final/rehearsal.json` |
| JUnit reports | `artifacts/phase3/tests-docker.xml`, `tests-windows.xml` |
| Evidence versioned | [phase3-validation.json](../evidence/phase3-validation.json) |
| Lệnh tái lập/đọc summary | [Runbook Phase 3](runbook.md#phase-3--runner-local-retry-và-cleanup) |

Code ở branch `m1/phase3-runner`, base HEAD lúc chạy
`68ab662049d04fd92e2bf6ac7081e634787b48b1`. Chưa commit/push thay bạn.
Base SHA không đại diện phần code chưa commit: summary/evidence ghi checksum
runner, source zip, config và support files của lần chạy. Generated data,
package và logs được Git ignore; evidence versioned không chứa credentials.
Lượt rehearsal trước khi thêm hai guards cuối vẫn giữ ở `artifacts/phase3/runs/`;
paths `phase3-final` phía trên là lượt với runner/config cuối cùng.

## Giới hạn và bước còn lại

- Cloud lifecycle mới kiểm chứng qua mock `gcloud`; chưa có IAM/billing,
  private network/dependency initialization, Dataproc job hoặc absence proof thật.
- Config cloud không có mặc định runnable: phải chốt resource, URI/checksum,
  service account, subnet, dependency init action và timing basis trước khi dùng.
  Idle/max-age cần cập nhật theo smoke/pilot và safety margin; không coi thời
  gian từ mock là số đo hiệu năng cloud.
- Force-kill/tắt máy có thể bỏ qua finally; TTL là fallback. M2 backup drill
  và M2/M3 consumer/contract review còn chưa thực hiện.
- Phase 4 sẽ thay commands/validators fixtures bằng module thật của owner.
  Không gọi rehearsal hiện tại là full pipeline, training hay serving hoàn tất.

AI hỗ trợ triển khai runner/tests và tài liệu. Các counts/pass statuses trên
được lấy từ lệnh local đã chạy; cloud và consumer nghiệp vụ được ghi pending.

## Kiểm chứng lại ngày 07/11/2026

Nhánh `m1/phase3-verification`, base `cfb8d0b` (đã có runner Phase 3).
Đã đọc lại personal guide, general/foundation/cooperation plan và Workstream A
của M1. Chỉ sửa phần bàn giao M1 và tài liệu/evidence Person 1; không thêm
dependency, thay runtime/contract hay triển khai business code của M2/M3.
Sau `git fetch origin`, `origin/main` trùng base; các file sửa không trùng
file đang thay đổi trên `origin/m2/m02-evaluation-contract` tại thời điểm kiểm tra.

Phát hiện và tái hiện `KeyError: output_checksums` khi Silver nhận Bronze
upload manifest có `source`, dù runner/runbook đã nhận dạng này. Đã sửa
`processing.bronze_to_silver.run_stage` nhận cả Bronze và selection manifest,
so đủ URI/checksum/size và toàn bộ source trước khi tạo output. Giữ nguyên
CLI, schema Silver và metadata upload của producer.

Rehearsal dùng lại helper local, đóng package mới từ source hiện tại và ghi
dưới `artifacts/phase3-recheck/`:

- Success và Silver failure: gate/status đúng; lỗi Silver chặn cả consumers.
- ML failure attempt `01` → attempt `02`: Silver/analytics reused, chỉ ML
  chạy lại; accepted manifest bytes/checksums cũ giữ nguyên.
- Silver Spark thật trên hai fixtures: **40 = 18 Silver + 2 duplicates +
  20 quarantine**.
- Runner với Bronze manifest mô phỏng metadata upload, đọc fixture local:
  **20 = 5 Silver + 1 duplicate + 14 quarantine**. Không phải upload GCS thật.
- Regression bổ sung: Bronze handoff thực qua Spark; sai checksum/size hoặc
  bỏ sót source bị từ chối trước Spark/output. Test handoff đã fail trước sửa
  và đạt sau sửa.

Kiểm tra cuối: `docker compose run --rm -T dev pytest -q tests
--junitxml=artifacts/phase3-recheck/tests-docker-final.xml` — **108 passed**
trong 215,99 giây, gồm 27 runner cases và 4 regression cases mới.
`docker compose run --rm -T quality`, repository check và `git diff --check`
đều **PASS**. Checksums source/package/reports và sáu run summaries được ghi
ở trường `revalidation` trong [evidence](../evidence/phase3-validation.json).
Phần đầu JSON và kết quả 05/11 phía trên giữ bằng chứng lịch sử; package cũ
không đại diện source sau bản sửa này. `.venv` Windows hiện thiếu base
interpreter nên lần này dùng Docker Linux đã khóa để kiểm chứng.

| Tech dùng trong công việc này | Mục đích |
|---|---|
| Python 3.11, argparse/subprocess/try-finally | CLI runner, thứ tự stage, timeout/exit code và cleanup |
| YAML/PyYAML, JSON và SHA-256 | Cấu hình, exact input/output manifests và kiểm tra reuse |
| PySpark 3.5.3, Parquet, Docker/Compose | Chạy Silver thật và read-back bằng runtime chung |
| pytest, Black, Flake8, Git | Regression, quality và nhánh M1 riêng |
| Google Cloud CLI/Dataproc/GCS | Boundary lifecycle được mock; chưa chạy cloud thật |

Công việc thuộc **M1 / Workstream A — Environment, ingestion, GCS và
Dataproc**, phần orchestration/retry/cleanup phục vụ **M04**. Bản sửa Bronze →
Silver là bàn giao nội bộ M1 với **Workstream B**. Workflow đã kiểm chứng:
`input manifest → Silver gate → analytics → ML → pipeline summary → cleanup`;
hai consumers đọc Silver độc lập, có thể chạy tuần tự trên một cluster.
Tích hợp nghiệp vụ M2/M3 thuộc Phase 4. Billing/IAM, cloud smoke/absence proof,
M2 backup drill và independent review vẫn pending. Merge vào `main` cần review
độc lập theo quy tắc repo.

AI hỗ trợ tìm lỗi, sửa code, chạy local checks và cập nhật bằng chứng này.
