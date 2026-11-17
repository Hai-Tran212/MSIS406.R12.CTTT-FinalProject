# Runner M1 → ML M2 → export M3 trên fixture

M2 có adapter local [run_ml.py](../../src/models/run_ml.py) để nối runner M1 với
preparation, ALS/popularity, evaluation và raw-ID export hiện có. Config mới chạy
**code Silver và ML thật trên dữ liệu synthetic**; analytics vẫn là placeholder,
không phải triển khai RFM/funnel của M3. Cloud và real-data acceptance còn riêng.

## Intuition, schema và pipeline

Runner M1 nhận một stage `ml`, còn M2 có ba receipts nghiệp vụ khác nhau.
Adapter giữ chúng nguyên vẹn bên trong một ML attempt, rồi publish receipt tổng
có đúng shared metadata/namespace mà runner yêu cầu. Không đổi ML objective,
weights, windows, candidate catalog hoặc evaluation population để ghép pipeline.

```text
completed raw-selection fixture
  -> M1 Bronze/Silver (real Spark code)
  -> analytics (explicit synthetic placeholder)
  -> ml (real M2 adapter, reads Silver directly)
       children/.../ml_preparation/.../manifest.json
       children/.../als_development/.../manifest.json
       children/.../serving_export/.../manifest.json
       manifest.json (stage=ml, published last)
```

[pipeline_ml_local.yaml](../../configs/pipeline_ml_local.yaml) là config integration
riêng; [pipeline.yaml](../../configs/pipeline.yaml) vẫn giữ rehearsal Phase 3.
[ml_pipeline.yaml](../../configs/ml_pipeline.yaml) chỉ nối component configs,
không khai báo lại parameters/semantics của chúng. Tất cả phải trỏ cùng protocol.

| Ranh giới | Điều kiện adapter thực thi |
|---|---|
| CLI | Nhận flags của runner, kể cả optional `--python-package`; validator dùng riêng `--manifest` |
| Namespace | Receipt tổng ở `run_id=.../stage=ml/attempt_id=...`; tất cả child outputs/checksums ở bên trong attempt này |
| Provenance | Giữ exact runner URIs cho outer config/upstream/package; child stages dùng local URIs normalized như trước |
| Shared fields | Có `input_sources` chứa đủ component files, `python_package` hoặc null, config/upstream checksums và shared contract version |
| Child chain | Silver → preparation → comparison → serving; cùng run/attempt/code SHA cho các ML children |
| Counts | Train/evaluation/generated/served/missing/cold counts riêng; không lấy evaluation users làm served population |
| Publication | Chỉ publish outer completed manifest khi đủ ba child receipts, bytes và counts đã được owner validators xác minh |

Outer `outputs` alias hai raw-ID tables của serving child; `metrics` trỏ tới
comparison JSON; `children.serving` là receipt M3 nên nhận. M3 dùng
[consumer checks của handoff](serving_export.md), không cần chạy validator
producer tổng hoặc giữ training data. `models.run_ml --manifest` dành cho M1/M2
acceptance/reuse: recheck producer inputs và byte identities, không start Spark,
refit model hoặc đọc final partitions. Owner checks theo cơ chế chọn development
files hiện có; chúng không hash raw CSV upstream của Silver.

## Fixture và lệnh chạy

[pipeline_ml_fixture.csv](../../tests/fixtures/pipeline_ml_fixture.csv) chứa 20
development events từ các cases M02, chuyển thành đúng 9 raw fields. Không có
final-window rows. Fingerprints/sessions được M1 tính lại từ raw; expected ML
counts vẫn đối chiếu độc lập: 10 train + 10 holdout, 6 train pairs, 3 users,
3 candidates, 2 evaluation users, **3 served users** và 1 global fallback.
[Selection manifest](../../tests/fixtures/pipeline_ml_input_manifest.json) khóa
checksum/byte size của CSV nhỏ, không giả làm Silver output.

Chạy từ repo root trong Docker runtime đã khóa:

```powershell
$codeSha = git rev-parse HEAD
docker compose run --rm -T dev python scripts/run_pipeline.py --input tests/fixtures/pipeline_ml_input_manifest.json --output artifacts/ml-runner --config configs/pipeline_ml_local.yaml --run-id ml-fixture --attempt-id 01 --code-sha $codeSha
```

Summary nằm ở `artifacts/ml-runner/run_id=ml-fixture/stage=pipeline/attempt_id=01/pipeline_summary.json`.
Receipt M2 ở cùng run, `stage=ml/attempt_id=01/manifest.json`. Lấy exact URIs từ
accepted manifest/summary khi đọc artifacts, không tự ghép đường dẫn `current`.
Source chưa commit chưa được HEAD đại diện; commit trước handoff cần tái lập.

Validator CLI riêng, không fit/train:

```powershell
docker compose run --rm -T dev python -m models.run_ml --manifest artifacts/ml-runner/run_id=ml-fixture/stage=ml/attempt_id=01/manifest.json
```

Local `--python-package` là checksum attachment để khớp runner provenance;
local code vẫn chạy từ checkout. Nó không chứng minh worker/Dataproc đã chạy
archive đó. [GCS/Dataproc I/O bổ sung](remote_io.md) có explicit opt-in và
kiểm thử transport mô phỏng; live cloud verification vẫn pending.

## Failure, retry và kiểm chứng

Failure có thể để lại completed child/partial files, nhưng không có outer
completed receipt. Retry dùng attempt mới. Runner chỉ reuse stage đã accepted
khi code/input/config/files/package và owner validator vẫn khớp. Thay một
component config đã được chốt sẽ làm accepted ML receipt không còn reusable.
Các điều kiện của [runner M1](../person1/ingestion/runbook.md#phase-3--runner-local-retry-và-cleanup)
tiếp tục áp dụng; adapter không thêm auto-retry hoặc nới provenance checks.

```powershell
docker compose run --rm -T dev pytest -q -p no:cacheprovider tests/models/test_ml_runner.py
powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/verify.ps1 -Scope all
```

Integration test gọi subprocess thật qua runner: ML bị giới hạn cố ý ở attempt
đầu, Silver/analytics vẫn accepted; sau đó nới lại local bound, reuse hai stage
đó và chạy ML thật ở attempt mới. Lượt cuối reuse tất cả qua owner validator,
không refit. Tests kiểm tra thêm relative output URIs, package identity, config
drift, child namespace, output inventory và counts. Analytics placeholder được
giữ rõ trong config/summary; fixture pass không xác nhận dữ liệu thật hoặc M3
acceptance. M1 review adapter contract và M3 review export semantics còn pending.
