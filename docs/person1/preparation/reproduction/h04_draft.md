# Reproduction — H04 draft cho H02 v5

M1-06/T07/T10, cập nhật 18/11/2026. **Phần data/config/commands đã chuẩn bị;
expected metrics/tolerance và comparison identities còn chờ M2 H03.**
Đây chưa phải lượt rerun của M3 hoặc bằng chứng F05 đã hoàn tất.

## 1. Inputs đã có

| Thành phần | Reference |
|---|---|
| Data/source/config/runtime identities | [Inventory v5](../inventory/current_v5.md) |
| Gói nhận | `h02-expanded-m1-to-m2-20261118.zip` và `.sha256`, đã gửi M2 theo xác nhận người dùng |
| V5 Silver manifest | `artifacts/cohort-h02-v5-20261118/runs/run_id=cohort-h02-v5-20261118/stage=bronze_to_silver/attempt_id=01/manifest.json` |
| Execution source của gói | `6c77ea1b70cf3d20fc4fd5e99369a4330820bc57`, exact snapshot theo checksum archive |
| Mode / event bound | `configs/als_eval_only.yaml`, `evaluation_users`, 200.000 events |
| Data evidence | [Expanded H02](../../evidence/h02-expanded-cohort-20261118.json) |
| Policy/commands producer | [V4/v5 execution record](../../ingestion/h02_v4_results.md) |

Gói có source, primary v5 data và parent-v4 lineage. Không cần hai CSV gốc
nhiều GB. Git checkout một mình không chuyển dữ liệu. Giải nén vào folder
mới theo README của gói; kiểm source/data/parent hashes trước khi dùng.

Khi H03 tới, đối chiếu source/config M2 thực dùng với snapshot ở đây. Nếu M2
có thay đổi execution code/config, cập nhật H04 bằng đúng version đó, giữ
nguyên receipts cũ. Không dùng SHA publish tài liệu để relabel run lịch sử.

## 2. Working directory và commands sẵn sàng

Các commands dưới đây dành cho source snapshot đã giải nén từ gói, chưa được
chạy như một M3 rerun. Từ folder nhận chứa `handoff.json` và `source/`, vào
`source/` chứa `compose.yaml`; Compose mount đúng folder này tại `/workspace`.
Đặt namespace mới cho mỗi người/lượt chạy. Nếu retry chỉ comparison, giữ
đúng `$prep` đã hoàn thành và chọn comparison attempt mới.

```powershell
Set-Location source
$delivery = Get-Content -Encoding UTF8 -LiteralPath ../handoff.json -Raw | ConvertFrom-Json
$silverManifest = $delivery.silver_manifest
$silver = Get-Content -Encoding UTF8 -LiteralPath $silverManifest -Raw | ConvertFrom-Json
$silverInput = "$($silver.output_uri)/silver"
$codeSha = $delivery.code_sha
$maxEvents = $delivery.max_events
$project = 'm3-v5-reproduction'
$output = 'artifacts/m3-v5-reproduction-20261118'
$runId = 'm3-v5-reproduction-20261118'
$attemptId = '01'
$prep = "$output/run_id=$runId/stage=ml_preparation/attempt_id=$attemptId"
$comparison = "$output/run_id=$runId/stage=als_development/attempt_id=$attemptId"
if ((Test-Path -LiteralPath $prep) -or (Test-Path -LiteralPath $comparison)) { throw 'Use a new run/attempt' }

docker compose -p $project run --rm -T dev python -m common.manifest --manifest $silverManifest
if ($LASTEXITCODE -ne 0) { throw 'Silver manifest invalid' }
docker compose -p $project run --rm -T dev python scripts/check_ml_readiness.py --input $silverInput --input-manifest $silverManifest --config configs/evaluation_protocol.yaml --als-config configs/als_eval_only.yaml --serving-config configs/serving.yaml --max-events $maxEvents --output artifacts/m3-v5-readiness-01.json
if ($LASTEXITCODE -ne 0) { throw 'Readiness inspection failed' }
$ready = Get-Content -Encoding UTF8 -LiteralPath artifacts/m3-v5-readiness-01.json -Raw | ConvertFrom-Json
if ($ready.generation_scope -ne 'evaluation_users' -or -not $ready.ready_for_current_als) { throw 'Eval-only workload not ready' }

docker compose -p $project run --rm -T dev python -m models.prepare_training_data --input $silverInput --input-manifest $silverManifest --output $output --config configs/evaluation_protocol.yaml --run-id $runId --attempt-id $attemptId --code-sha $codeSha --storage local
if ($LASTEXITCODE -ne 0) { throw 'Preparation failed; stop before comparison' }
docker compose -p $project run --rm -T dev python -m models.run_als --input $prep --input-manifest "$prep/manifest.json" --output $output --config configs/als_eval_only.yaml --run-id $runId --attempt-id $attemptId --code-sha $codeSha --storage local
if ($LASTEXITCODE -ne 0) { throw 'Comparison failed; preserve attempt/logs' }
```

Chỉ dùng metadata `code_sha` như trên trong đúng delivered snapshot. Với một
Git checkout khác, record SHA/package thực của execution đó. Source/version
cho independent rerun cuối phải khớp H03/H04 đã hoàn thiện.

`run_als` chạy cả ALS và popularity. `als.yaml` mặc định cần 30.174.036 pairs
trên v5; không dùng thay `als_eval_only.yaml`. Serving/full-pipeline flags
không phải gate ở đây. Giữ nguyên caps 100k interactions/1M pairs và protocol.

## 3. Expected counts từ preflight v5

| Nội dung | Giá trị |
|---|---:|
| Silver / duplicates / quarantine | 60.925 / 58 / 0 |
| Train / holdout events | 38.140 / 22.785 |
| Train users / candidate items / interactions | 2.697 / 11.188 / 21.331 |
| Raw label users / excluded users | 159 / 81 |
| Evaluation users / eligible purchase pairs | 78 / 100 |
| Generation users / scoring pairs | 78 / 872.664 |
| Requested / effective K | 10 / 10 |

Counts là observations của data/readiness, chưa phải v5 model outputs.
Với completed eval-only comparison theo contract hiện tại, mỗi prediction
table và mỗi per-user metric table có 78 rows. Cả hai model giữ cùng frozen
evaluation denominator và catalog; missing counts phải báo riêng từng model,
không dùng chúng để định nghĩa lại population.

## 4. Read-back và phần còn chờ H03

Sau khi chạy thật, dùng owner validators và đọc metrics mà không fit lại:

```powershell
docker compose -p $project run --rm -T dev python -c "import sys; from common.storage import read_json; from models.prepare_training_data import validate_preparation_manifest; validate_preparation_manifest(read_json(sys.argv[1])); print('PASS: preparation receipt')" "$prep/manifest.json"
if ($LASTEXITCODE -ne 0) { throw 'Preparation receipt invalid' }
docker compose -p $project run --rm -T dev python -c "import sys; from common.storage import read_json; from models.run_als import validate_als_manifest; validate_als_manifest(read_json(sys.argv[1])); print('PASS: comparison receipt')" "$comparison/manifest.json"
if ($LASTEXITCODE -ne 0) { throw 'Comparison receipt invalid' }
Get-Content -Encoding UTF8 -LiteralPath "$comparison/metrics.json" -Raw
```

| M2 cần giao từ H03 v5 | Trạng thái |
|---|---|
| Exact execution source/config identities và commands thực chạy | Chờ H03 |
| Preparation manifest và năm bảng/mappings | Chờ H03 |
| Original comparison manifest, metrics JSON, model references | Chờ H03 |
| Bốn prediction/per-user metric Parquet tables và logs | Chờ H03 |
| Expected MAP/Recall/coverage, tolerance/tie handling | Chờ H03; không tự điền |
| Actual comparison duration và phạm vi timing | Chờ H03 |

M3 sau đó chạy độc lập và ghi logs/read-back, exact source/config/input cùng
so sánh expected counts/tolerance. Không bắt Parquet/model bytes hoặc part
filenames giống nhau sau refit. Review receipt một mình không thay original
model outputs. Giữ bộ evidence v3 như lịch sử, không trộn với số liệu v5.

Rerun từ Silver kiểm preparation/model/evaluation. Nếu replay từ raw cohort
thì gồm thêm Silver ETL; không gọi đó là đã scan lại toàn nguồn. Comparison
duration gồm hai model, validation và I/O, không phải timer riêng từng model.
