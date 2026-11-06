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
