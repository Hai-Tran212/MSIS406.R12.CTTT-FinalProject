# H04 — reproduction cho baseline H02/H03 v5

Cập nhật 19/11/2026, M1-06/M1-07, T07/T10. Giữ tên file cũ để các links
hiện có tiếp tục hoạt động. H03 đã nhận và M1 đã read-back model/predictions/
metrics. M3 đã giao receipts của independent refit với comparison PASS.
M1 chấp nhận phần data/cohort; xác nhận ML của M2 vẫn là mục riêng.

**Follow-up 20/11/2026:** M1 đã nhận declaration accepted của M2 cho review
baseline từ `M2_ACK_DRAFT.txt`; nguồn/scope/delivery được ghi tại
[record mới](../../evidence/h03-h04-history-review-20261120.json).
M2 producer phương pháp thứ ba đã hoàn thành; dùng
[H04 History + Popularity](h04_history_popularity_20261120.md) cho source
`959b812`. Các lệnh/số liệu baseline `9ed413c` dưới đây giữ nguyên.

## 1. Source, input và delivery đã cố định

| Thành phần | Identity |
|---|---|
| Source tạo cohort/Silver của M1 | `6c77ea1b70cf3d20fc4fd5e99369a4330820bc57` cùng policy snapshots v4/v5 trong gói H02 |
| Execution source H03 và M3 H04 | `9ed413c5f6fa2120b9a5f8fa0b9d6d2b790a746e`, có trên `origin/m1/h02-v4-eval-cohort` |
| H03 ZIP | `m2-h03-v5-20261119.zip`, 16.661.171 bytes |
| H03 ZIP SHA-256 | `f69c6fa3cb5c3feadc10bc884ac1e70d8cfb7d2e66ccf5f528aff1a635e48745` |
| Silver manifest SHA-256 | `db824408546b3c4b8d9cf2bc45b7ef17c0eaa524292c0876e32e4e39f91ad4a1` |
| H03 preparation manifest SHA-256 | `a49cf4560fa80e207584fbca9ba88f3e6e395253395e3a1b6df48d1a97c76fdd` |
| H03 comparison manifest SHA-256 | `9a1e44b4f422aa7b8d20e3c156d33a79493ddfe1bb5530e9f802db3ad3cec32d` |
| Config graph và exact hashes | [H03 evidence](../../../ml/evidence/h03_v5_20261119.json), `configurations` |
| Historical H02 delivery/data/runtime | [Inventory v5](../inventory/current_v5.md), [expanded H02 evidence](../../evidence/h02-expanded-cohort-20261118.json) |

H03 là data overlay gồm v4/v5 bounded input/lineage, năm preparation tables,
model ALS, metrics, bốn prediction/per-user tables, logs và read-back tools.
Source lấy riêng bằng Git archive đúng execution SHA để giữ exact bytes,
không dùng checkout bị chuyển line endings. Không cần hai CSV gốc nhiều GB.
Không đổi source SHA hoặc sửa receipts H02/H03/H04 đã hoàn thành.

Runtime: Python 3.11.14, Java 11.0.29, Spark 3.5.3, UTC, `local[2]`, driver
setting 1g, shuffle partitions 4, image `bigdata-project-runtime:0.1.0`.
Image ID M2: `sha256:d23cb6b5cb0634991f2c076690e7dca0f264062180c1e75f0d1848d2e30cece4`;
M1 read-back: `sha256:6f2061a3ba1887f2dfbdfbe19eb7c411f593084450822bcabb12a75b69fa1734`.
Cùng tag/versions không có nghĩa hai image byte-identical. Peak RAM chưa đo.

## 2. Nhận source và data tại folder mới

Chạy từ Git repository có execution commit; Docker Desktop Linux containers
đã chạy và Docker CLI có trên PATH. Sửa đường dẫn ZIP theo máy nhận.

```powershell
$ErrorActionPreference = 'Stop'
$payloadZip = (Resolve-Path 'D:\tranh\Download\m2-h03-v5-20261119.zip').Path
$expectedSha = 'f69c6fa3cb5c3feadc10bc884ac1e70d8cfb7d2e66ccf5f528aff1a635e48745'
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $payloadZip).Hash.ToLowerInvariant() -ne $expectedSha) { throw 'H03 ZIP checksum mismatch' }
$codeSha = '9ed413c5f6fa2120b9a5f8fa0b9d6d2b790a746e'
git cat-file -e "$codeSha^{commit}"
if ($LASTEXITCODE -ne 0) { throw 'Fetch the execution commit before receiving' }
$receiver = Join-Path (Get-Location) '.worktrees/h04-v5-receiver-20261119'
$sourceZip = Join-Path (Get-Location) 'artifacts/h04-source-9ed413c-20261119.zip'
if ((Test-Path -LiteralPath $receiver) -or (Test-Path -LiteralPath $sourceZip)) { throw 'Use a new receiver/source archive path' }
git archive --format=zip --output $sourceZip $codeSha
if ($LASTEXITCODE -ne 0) { throw 'Source archive failed' }
Expand-Archive -LiteralPath $sourceZip -DestinationPath $receiver
Expand-Archive -LiteralPath $payloadZip -DestinationPath $receiver
Set-Location $receiver
```

Folder hiện tại phải chứa `compose.yaml`, `src/`, `configs/` và overlay
`artifacts/`, `data/`. Compose mount chính folder này tại `/workspace`; các
absolute URI `/workspace/...` trong receipts chỉ có nghĩa trong container.
M1 đã kiểm gói ở `artifacts/m1-reviews/m2-h03-v5-20261119/attempt-01/`;
không cần giải nén lại để đọc outputs trên máy M1.

## 3. Direct CLIs cho independent rerun

Mỗi lượt dùng run/attempt mới. Các commands dưới đây tương ứng đường chạy
M3 đã ghi, với namespace khác để tránh overwrite. M3 gặp lỗi biểu thức
PowerShell `-replace` của wrapper H03 và dùng local wrapper tương đương;
ở đây dùng `.Replace()` và direct CLIs, không sửa wrapper trong gói.

```powershell
$codeSha = '9ed413c5f6fa2120b9a5f8fa0b9d6d2b790a746e'
$shared = 'artifacts/m2-h03-v5-20261119'
$silverManifest = 'artifacts/cohort-h02-v5-20261118/runs/run_id=cohort-h02-v5-20261118/stage=bronze_to_silver/attempt_id=01/manifest.json'
$silverInput = ((Split-Path -Parent $silverManifest).Replace('\', '/')) + '/silver'
$runId = 'm3-h03-v5-rerun-20261119-03'
$attemptId = '01'
$output = "artifacts/$runId"
$prep = "$output/run_id=$runId/stage=ml_preparation/attempt_id=$attemptId"
$comparison = "$output/run_id=$runId/stage=als_development/attempt_id=$attemptId"
$reference = "$shared/run_id=m2-h03-v5-20261119/stage=als_development/attempt_id=01/manifest.json"
if (Test-Path -LiteralPath $output) { throw 'Use a new run/output namespace' }

# Windows PowerShell native stderr progress is harmless; check exit codes.
$ErrorActionPreference = 'Continue'
docker compose -p $runId run --rm -T dev python "$shared/verify_delivery.py" --manifest "$shared/handoff.json" --output "$output/delivery-verification.json"
if ($LASTEXITCODE -ne 0) { throw 'Source/payload verification failed' }
docker compose -p $runId run --rm -T dev python -m common.manifest --manifest $silverManifest
if ($LASTEXITCODE -ne 0) { throw 'Silver read-back failed' }
docker compose -p $runId run --rm -T dev python -m models.prepare_training_data --input $silverInput --input-manifest $silverManifest --output $output --config configs/evaluation_protocol.yaml --run-id $runId --attempt-id $attemptId --code-sha $codeSha --storage local
if ($LASTEXITCODE -ne 0) { throw 'Preparation failed; preserve outputs/logs' }
docker compose -p $runId run --rm -T dev python -m models.run_als --input $prep --input-manifest "$prep/manifest.json" --output $output --config configs/als_eval_only.yaml --run-id $runId --attempt-id $attemptId --code-sha $codeSha --storage local
if ($LASTEXITCODE -ne 0) { throw 'Comparison failed; preserve outputs/logs' }
docker compose -p $runId run --rm -T dev python "$shared/validate_h03.py" --preparation-manifest "$prep/manifest.json" --comparison-manifest "$comparison/manifest.json" --declaration "$shared/comparison-declaration.json" --output "$output/owner-readback.json"
if ($LASTEXITCODE -ne 0) { throw 'Model/prediction/metric read-back failed' }
docker compose -p $runId run --rm -T dev python "$shared/compare_rerun.py" --reference $reference --actual "$comparison/manifest.json" --output "$output/rerun-comparison.json"
if ($LASTEXITCODE -ne 0) { throw 'Rerun differences: investigate before changing tolerance' }
```

Lưu argv, exit codes, logs và output receipts cho lượt chạy thực; không coi
đoạn lệnh trong tài liệu là evidence một lượt chạy mới. Muốn chỉ kiểm outputs
đã nhận, dùng `verify_delivery.py` và `validate_h03.py` trên manifests H03,
với validation output mới; không cần preparation/refit.

`run_als` chạy cả ALS và weighted popularity. Giữ `als_eval_only.yaml`,
frozen evaluation users và full train item catalog; default `als.yaml` cần
30.174.036 pairs trên v5. Giữ caps 100k interactions/1M pairs. Không dùng
`models.run_ml` hoặc yêu cầu serving child receipt cho baseline này.

## 4. Expected counts, metrics và tolerance của H03

| Nội dung | Giá trị |
|---|---:|
| Silver / duplicates / quarantine | 60.925 / 58 / 0 |
| Train / development holdout events | 38.140 / 22.785 |
| Train users / candidate items / interactions | 2.697 / 11.188 / 21.331 |
| Raw label users / excluded users | 159 / 81 |
| Evaluation users / eligible purchase pairs | 78 / 100 |
| Generation users / scoring pairs | 78 / 872.664 |
| Requested / effective K | 10 / 10 |
| Rows mỗi prediction và mỗi per-user metric table | 78 |
| Recommendations mỗi method / mỗi user | 780 / 10 |
| Missing prediction users mỗi method | 0 |

| Method | MAP@10 | Recall@10 | Coverage@10 (fraction) |
|---|---:|---:|---:|
| ALS | 0.11244403744403744 | 0.24465811965811968 | 0.01519485162674294 |
| Weighted popularity | 0.10063085063085064 | 0.24786324786324784 | 0.000893814801573114 |

Coverage dạng phần trăm tương ứng 1.519485% và 0.089381%. Không trộn fraction
và percent khi ghép report. Absolute tolerance giữa refits là `1e-6`,
relative tolerance 0 theo M2. Counts, input/config identities, frozen users,
labels và candidates phải khớp. So sánh semantic equality của cả năm
preparation tables và ordered top-K; tie theo score giảm/raw product ID tăng.
Ranking khác cần kiểm scores/ties, không nới tolerance để che sai population.
Không yêu cầu model/Parquet bytes hoặc part filenames giống giữa hai refits.

Train `[2019-10-01,2019-11-01)` và holdout `[2019-11-01,2019-11-15)` UTC,
weights view/cart/purchase/remove=1/3/5/0; repeat purchases được phép, missing
lists đóng góp zero trên frozen denominator. Không tuning hoặc final-test run.

H03 preparation receipt duration 35.554076 s; comparison 90.222033 s.
Command wall times 50.128 s và 104.984 s. Comparison gồm cả hai methods,
validation và I/O, không phải riêng thời gian fit ALS; peak RAM chưa đo.

## 5. Kết quả nhận H03 và M3 rerun

- M1 kiểm SHA-256/ZIP CRC, exact 239 source files và 483 payload files; owner
  read-back load model, kiểm full train factors và tính lại mọi per-user/scalar
  metric từ persisted predictions đều PASS, không fit lại model.
- M3 giao run `m3-h03-v5-rerun-20261119-02`, attempt `01`, source `9ed413c`.
  Sáu bước trong `commands.json` exit 0; comparison PASS, `differences=[]`,
  preparation semantic equality và ordered top-K equality đều đã kiểm.
- M1 đối chiếu sáu receipts nhận từ M3: manifest hashes và original Silver
  identity khớp, counts/metrics khớp H03. Gói M3 là compact receipts, không
  chứa model/Parquet để M1 đọc lại payload của chính lượt M3; không gọi việc
  kiểm receipts này là một independent refit mới của M1.
- M3 dùng wrapper local với commands tương đương vì vấn đề path normalization;
  wrapper local/logs và model/Parquet của rerun vẫn do M3 lưu. Gói này không
  chứa wrapper local đó để M1 kiểm byte-for-byte.

[M1 acknowledgement](h04_m1_acknowledgement_20261119.md) xác nhận v5 là input
development comparison chính thức trong phạm vi data của M1.
[Review evidence](../../evidence/h04-v5-review-20261119.json) ghi received
references. Follow-up 20/11 ghi nhận ACK ML baseline M2 với đúng nhãn draft
và phạm vi supplied-receipt review; không tự xác nhận M3 đã nhận ACK đó.
Không sửa flags trong immutable receipts cũ.

78 warm users/100 labels là cohort development có giới hạn, không phải
ngưỡng đủ cho statistical significance. Holdout aggregates đã được xem trong
EDA và ảnh hưởng sizing; không gọi là untouched final test hoặc representative
population. Rerun này bắt đầu từ Silver, không scan lại monthly raw sources.
Phương pháp bổ sung đã có producer M2 và H04 riêng; replay/ACK mới của M3
còn pending. Evidence baseline không tự áp dụng cho lượt rerun phương pháp thêm.
