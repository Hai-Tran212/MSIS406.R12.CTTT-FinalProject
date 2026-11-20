# H04 extension — History + Popularity trên H02 v5

M1-06/M1-07, T07/T10, cập nhật 20/11/2026. **M2 producer hoàn thành; M1 đã
nhận và đọc lại outputs PASS. M3 independent replay/ACK cho phương pháp thêm
còn pending.** H04 baseline tại source `9ed413c` giữ nguyên phạm vi hai
phương pháp; không đổi nó thành evidence cho lượt chạy mới.

Nguồn: [M2 H03 extension](../../../ml/history_popularity_v5_20261120.md),
[manuscript ba phương pháp](../../../ml/three_method_comparison_20261120.md),
[M2 evidence](../../../ml/evidence/history_popularity_v5_20261120.json) và
[M1 receive/status follow-up](../../evidence/h03-h04-history-review-20261120.json).

## 1. Source và inputs đã đủ

| Thành phần | Identity |
|---|---|
| Execution source cho History + Popularity | `959b812c8c51551c9d0dd4928d03e70bb8e7449c` |
| M2 publication chứa tài liệu/evidence mới | `a61663e4328617047e9560c703eee7c866c887e0`; không thay execution SHA |
| H03 ZIP cũ | `m2-h03-v5-20261119.zip`, 16.661.171 bytes |
| H03 ZIP SHA-256 | `f69c6fa3cb5c3feadc10bc884ac1e70d8cfb7d2e66ccf5f528aff1a635e48745` |
| ZIP overlay mới | `m2-history-popularity-v5-20261120.zip`, 138.181 bytes |
| Overlay SHA-256 | `56c0397ac0fbe3659ebb7ab03112151d6d9cef1e020f2e873980a60b34b1ccb2` |
| Exact preparation manifest SHA-256 | `a49cf4560fa80e207584fbca9ba88f3e6e395253395e3a1b6df48d1a97c76fdd` |
| Original Silver manifest SHA-256 | `db824408546b3c4b8d9cf2bc45b7ef17c0eaa524292c0876e32e4e39f91ad4a1` |
| M2 producer manifest SHA-256 | `9700610e3bd2fd67393a531d9067b50ea2589414659062c11ac9c66c8d94181b` |

ZIP mới chỉ chứa outputs, logs, analysis và helpers của phương pháp thêm.
Source lấy từ Git; input/mappings/labels dùng lại H03 ZIP. Không cần CSV
monthly gốc, rerun preparation, ALS hoặc serving. Giữ `configs/history_popularity.yaml`
và protocol/weights/windows/K/candidate catalog đã chốt; không đổi config
acceptance flags để làm comparator pass.

Runtime: Python 3.11.14, Java 11.0.29, Spark 3.5.3, UTC, `local[2]`, driver
setting `1g`, shuffle 4, image tag `bigdata-project-runtime:0.1.0`.
M2 image ID là `sha256:d23cb6b5cb0634991f2c076690e7dca0f264062180c1e75f0d1848d2e30cece4`.
Người nhận ghi image ID thực; cùng tag không tự chứng minh image bytes giống nhau.

## 2. Nhận vào source root mới

Chạy từ repository đã có origin. Thay hai đường dẫn ZIP và dùng receiver mới.
Git archive giữ exact source bytes; sau khi export không lấy HEAD của
repository cha làm execution SHA. Compose mount root nhận tại `/workspace`.

```powershell
$ErrorActionPreference = 'Stop'
$executionSha = '959b812c8c51551c9d0dd4928d03e70bb8e7449c'
$oldZip = (Resolve-Path '<path-to-m2-h03-v5-20261119.zip>').Path
$newZip = (Resolve-Path '<path-to-m2-history-popularity-v5-20261120.zip>').Path
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $oldZip).Hash.ToLowerInvariant() -ne 'f69c6fa3cb5c3feadc10bc884ac1e70d8cfb7d2e66ccf5f528aff1a635e48745') { throw 'H03 ZIP mismatch' }
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $newZip).Hash.ToLowerInvariant() -ne '56c0397ac0fbe3659ebb7ab03112151d6d9cef1e020f2e873980a60b34b1ccb2') { throw 'History ZIP mismatch' }
git fetch origin m2/m02-evaluation-contract
if ($LASTEXITCODE -ne 0) { throw 'Fetch failed' }
$sourceZip = Join-Path (Get-Location) 'artifacts/history-source-959b812-20261120.zip'
$receiver = Join-Path (Get-Location) '.worktrees/history-receiver-20261120'
if ((Test-Path -LiteralPath $sourceZip) -or (Test-Path -LiteralPath $receiver)) { throw 'Use new receive paths' }
git archive --format=zip --output $sourceZip $executionSha
if ($LASTEXITCODE -ne 0) { throw 'Execution source archive failed' }
Expand-Archive -LiteralPath $sourceZip -DestinationPath $receiver
Expand-Archive -LiteralPath $oldZip -DestinationPath $receiver
Expand-Archive -LiteralPath $newZip -DestinationPath $receiver
Set-Location $receiver
$ErrorActionPreference = 'Continue'
docker compose -p history-receive-check run --rm -T dev python artifacts/m2-history-popularity-v5-20261120/verify_delivery.py --root .
if ($LASTEXITCODE -ne 0) { throw 'Source/input/output transfer check failed' }
```

Dùng verifier mới: source inventory H03 cũ mô tả `9ed413c`, còn lượt này
cần `959b812`. Verifier mới kiểm 254 source files, 37 payload files mới
và 484 H03 files, gồm H03 handoff metadata. Không giải nén đè một attempt cũ.

## 3. M3 chạy phương pháp thêm

Có thể dùng wrapper M2 đã có để lưu commands.json tự động. Chạy từ receiver
root ở trên, chọn namespace mới và giữ console log:

```powershell
$runId = 'm3-history-popularity-v5-rerun-20261120'
$output = "artifacts/$runId"
$consoleLog = "artifacts/$runId-console.log"
if ((Test-Path -LiteralPath $output) -or (Test-Path -LiteralPath $consoleLog)) { throw 'Use a new run/output namespace' }
$ErrorActionPreference = 'Continue'
powershell -NoProfile -ExecutionPolicy RemoteSigned -File artifacts/m2-history-popularity-v5-20261120/reproduce.ps1 -RunId $runId -AttemptId 01 *> $consoleLog
if ($LASTEXITCODE -ne 0) { throw 'Preserve attempt/log and investigate before retry' }
Get-Content -Raw -Encoding UTF8 "$output/rerun-comparison.json"
```

Nếu dùng direct CLIs thay wrapper, chuỗi tương đương là bên dưới. Chọn một
cách cho mỗi namespace; tự lưu argv/exit codes/console log khi dùng direct
CLIs. Đây là hướng dẫn M3, không phải một lượt refit đã được M1 thực hiện.

```powershell
$executionSha = '959b812c8c51551c9d0dd4928d03e70bb8e7449c'
$shared = 'artifacts/m2-history-popularity-v5-20261120'
$prep = 'artifacts/m2-h03-v5-20261119/run_id=m2-h03-v5-20261119/stage=ml_preparation/attempt_id=01'
$reference = "$shared/run_id=m2-history-popularity-v5-20261120/stage=history_popularity_development/attempt_id=01/manifest.json"
$runId = 'm3-history-popularity-v5-rerun-20261120'
$output = "artifacts/$runId"
$actual = "$output/run_id=$runId/stage=history_popularity_development/attempt_id=01/manifest.json"
if (Test-Path -LiteralPath $output) { throw 'Use a new run/output namespace' }
$ErrorActionPreference = 'Continue'
docker compose -p $runId run --rm -T -e PYTHONDONTWRITEBYTECODE=1 dev python -m models.run_history_popularity --input $prep --input-manifest "$prep/manifest.json" --output $output --config configs/history_popularity.yaml --run-id $runId --attempt-id 01 --code-sha $executionSha --storage local
if ($LASTEXITCODE -ne 0) { throw 'History stage failed' }
docker compose -p $runId run --rm -T -e PYTHONDONTWRITEBYTECODE=1 dev python -m models.read_history_popularity --manifest $actual --output "$output/owner-readback.json"
if ($LASTEXITCODE -ne 0) { throw 'Persisted read-back failed' }
docker compose -p $runId run --rm -T -e PYTHONDONTWRITEBYTECODE=1 dev python "$shared/compare_runs.py" --reference $reference --actual $actual --output "$output/rerun-comparison.json"
if ($LASTEXITCODE -ne 0) { throw 'Rerun comparison failed; investigate before changing tolerance' }
```

Wrapper và direct CLIs chỉ chạy added method → read-back → compare.
Không dùng reviewer hai-model cũ hoặc ALS/serving validator cho receipt này.

## 4. Expected results và yêu cầu trả lại

| Method | MAP@10 | Recall@10 | Coverage@10 (fraction) |
|---|---:|---:|---:|
| ALS, baseline giữ nguyên | 0.11244403744403744 | 0.24465811965811968 | 0.01519485162674294 |
| Weighted popularity, baseline giữ nguyên | 0.10063085063085064 | 0.24786324786324784 | 0.000893814801573114 |
| Weighted history + popularity, M2 producer | 0.1863425925925926 | 0.34134615384615385 | 0.03316052913836253 |

Cả ba methods giữ 78 users, 100 eligible labels, 11.188 candidates, K=10,
78 prediction rows và 78 per-user metric rows; missing=0. Method mới có
11.188 item-score rows và 780 recommendation entries. Coverage phần trăm
tương ứng 1.519485%, 0.089381% và 3.316053%; Recall là macro-average, không
phải 32 recovered pairs chia 100 labels.

Method mới có 31 hit users, 32 recovered pairs, 371 distinct recommended
items. History/fallback góp 460/320 entries và 24/8 hits. Conservative
candidate guard là 872.664, fallback expansion 780; không gọi guard là
số pairs đã exhaustive-score.

Counts, source/config/preparation/users/catalog/K phải khớp. Comparator
kiểm semantic equality cả ba tables và ordered lists; absolute scalar
metric tolerance `1e-6`, không yêu cầu Parquet bytes/part filenames giống.
Đối với replay mới, `same_run_control` phải là false. Producer self-control
không phải M3 F05; comparator không xác nhận ai đã chạy.

M3 trả commands.json, stage manifest, owner-readback.json, rerun-comparison.json,
console log và ACK hoặc changes_requested ghi run/attempt/source thực.
Giữ namespace/attempt cũ nếu lỗi; retry tạo namespace mới.

M2 history stage receipt 62.038887 s, command wall 72.844314 s; separate
read-back command 51.668186 s. Các số này gồm validation/I/O, không phải
fit-only timers hoặc speedup evidence. Không tuning, ItemKNN, cloud hay
final-test run mới.

## 5. Baseline ACK và phạm vi hoàn thành của M1

M1 đã nhận nội dung `accepted` của M2 cho review H04 baseline
`m3-h03-v5-rerun-20261119-02` tại `9ed413c`. Nguồn attachment giữ đúng tên
`M2_ACK_DRAFT.txt`; scope là kiểm supplied receipts, không claim M2 đã đọc
lại model/Parquet của chính M3. M2 publication báo người dùng đã gửi ACK cho
M3; M1 không tự ghi đó là delivery được xác nhận độc lập trong lượt này.
Nội dung/source hash nằm trong follow-up evidence mới.

M1 data ACK đã có; M3 baseline refit PASS đã được ghi trong Git. Lỗi 63 ký tự
ở Markdown M3 trước đây đã được sửa trong bản M3 trên main. Giữ nguyên raw
ACK wording và immutable checker flags; không chạy lại baseline chỉ vì
cập nhật status. Evidence 19/11 là snapshot cũ, follow-up 20/11 bổ sung
trạng thái thay vì sửa receipts.

M1 đã hoàn tất nhận input/output, read-back và hướng dẫn H03/H04 mở rộng.
Việc còn lại là M3 thực hiện replay mới và cập nhật report/slides từ bản ba
phương pháp của M2. M1 hỗ trợ data/path nếu có lỗi; không ghi F05 added
method là hoàn tất trước khi có lượt chạy thật và ACK của M3.
