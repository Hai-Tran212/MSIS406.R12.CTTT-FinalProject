# Ingestion — profiling, contract và runner local

New plan: [H04 v5/eval-only](../preparation/reproduction/h04_draft.md) là
đường dẫn reproduction hiện tại; [M1-04 v3](m104_local_path.md) giữ làm lịch sử.
Commands dưới đây mô tả các lượt ingestion trước đó, không thay identities v5.

Ngày: 2026-11-02 (Asia/Saigon). Health check mặc định chỉ đọc **10.000
logical records đầu mỗi file**, không hash toàn bộ source. Bộ kiểm tra
nằm trong `src/ingestion/profile_input.py`, dùng streaming CSV và runtime
Python đã khóa trong container; không cần khởi động Spark hoặc thêm package.

Nguồn: [eCommerce Behavior Data from Multi-Category Store](https://www.kaggle.com/datasets/mkechinov/ecommerce-behavior-data-from-multi-category-store).
Hai file local `data/raw/2019-Oct.csv` và `data/raw/2019-Nov.csv` giữ nguyên
bytes. Kích thước lần lượt 5.668.612.855 và 9.006.762.395 bytes được lấy từ
filesystem metadata, không cần đọc hết nội dung.

## Chạy bằng pip, uv hoặc Docker

Tất cả lệnh dưới đây chạy tại `bigdata_project` (thư mục có `compose.yaml`).
Với pip/uv, cài dependencies theo [hướng dẫn setup](../setup/dependencies.md)
trước. Hai lệnh host đều dùng Python 3.11 trong `.venv`.

pip, uv và Docker là các cách cài/chạy cùng một project. Cả ba dùng chung
arguments, run ID và output source profile:
`docs/person1/evidence/phase0-profile.json`. Chọn cách phù hợp với môi trường
của mình; không cần chạy cả ba. Run ID nhận diện lần xử lý dữ liệu và không
phụ thuộc công cụ cài package. Chạy lại cùng output sẽ cập nhật file đó.

**uv:**

```powershell
uv pip install --python .venv/Scripts/python.exe --require-hashes -r requirements.txt
uv run python src/ingestion/profile_input.py --input data/raw/2019-Oct.csv data/raw/2019-Nov.csv --output docs/person1/evidence/phase0-profile.json --config configs/project.yaml --run-id phase0-profile-20261102 --attempt-id 01
uv run python -m pytest -q tests/ingestion
```

**pip:**

```powershell
.\.venv\Scripts\python.exe -m pip install --require-hashes -r requirements.txt
.\.venv\Scripts\python.exe src/ingestion/profile_input.py --input data/raw/2019-Oct.csv data/raw/2019-Nov.csv --output docs/person1/evidence/phase0-profile.json --config configs/project.yaml --run-id phase0-profile-20261102 --attempt-id 01
.\.venv\Scripts\python.exe -m pytest -q tests/ingestion
```

**Docker**, sau khi [setup runtime](../../team_setup.md). Dùng cách này cho
Spark smoke/environment tests để bảo đảm Python/Java/Spark theo baseline:

```powershell
docker compose run --rm -T dev python src/ingestion/profile_input.py --input data/raw/2019-Oct.csv data/raw/2019-Nov.csv --output docs/person1/evidence/phase0-profile.json --config configs/project.yaml --run-id phase0-profile-20261102 --attempt-id 01
docker compose run --rm -T dev python src/ingestion/profile_input.py --input tests/fixtures/bronze_fixture.csv --output artifacts/profiles/fixture-health.json --config configs/project.yaml --run-id fixture-health-20261102 --attempt-id 01
docker compose run --rm -T dev pytest -q tests/ingestion
docker compose run --rm quality
```

Nếu chưa có dataset, thay hai input files bằng
`--input tests/fixtures/bronze_fixture.csv` trong lệnh pip hoặc uv. Fixture
cần output riêng, ví dụ `--output artifacts/profiles/fixture-health.json`,
để evidence source luôn mô tả dữ liệu thật. Fixture
có lỗi được tạo có chủ đích nên `health=fail` là kết quả mong đợi; mặc định
audit vẫn trả exit 0 khi đã xuất report. Để kiểm tra chặn pipeline, thêm
`--fail-on-issues` và mong đợi exit 2. Trên Linux, pip dùng `.venv/bin/python`.

`--max-records N` thay đổi giới hạn riêng từng file, không tính header.
Mặc định là 10.000. Không parse record kế tiếp sau giới hạn; buffer I/O có
thể đọc dư một ít bytes. `scope.csv_bytes_read_including_buffering` ghi số
bytes đã đọc qua CSV stream, bao gồm buffering. Nếu gặp đúng giới hạn,
scope vẫn là `sample` vì chưa thử đọc EOF. Mẫu prefix này không đại diện
thống kê cho toàn tháng; không suy ra tỷ lệ lỗi/duplicate toàn dataset.

Chỉ khi chủ động thêm `--full` mới scan mọi record; chỉ khi thêm
`--checksum` mới đọc toàn bộ source để SHA-256. Mặc định `sha256=null`,
`checksum_scope=not_computed`. Checksum nhỏ của config vẫn được tính.
Nếu cần giữ lịch sử nhiều lần chạy, đặt tên theo run/attempt; không đặt theo
pip/uv. Script không thay đổi raw.

## Các check

| Nhóm | Nội dung và cách diễn giải |
|---|---|
| CSV/schema | Đúng header 9 cột theo thứ tự; logical records đủ 9 fields. Parser hiểu quoted comma, escaped quote, multiline. |
| Null/blank | Count và tỷ lệ empty fields theo cột; whitespace-only được đếm riêng. Literal `<NULL>` là text, không bị coi là null. |
| Parseability | Timestamp UTC, BIGINT cho product/category/user IDs và numeric price. Mỗi cột có missing/parseable/unparseable. |
| Rules | Timestamp hợp lệ và thuộc tháng trong `dataset.months`; event type thuộc whitelist; IDs > 0 và nằm trong BIGINT; price hữu hạn và >= 0. |
| Optional fields | Category code/brand rỗng là warning; raw session nonblank, tối đa 128 ký tự, không control characters. Session thiếu/sai là warning vì downstream sẽ derive session. |
| Duplicate | Fingerprint SHA-256 trên JSON có fixed field order, explicit null. Đếm bản lặp sau bản đầu trong từng file đã đọc; không đếm cross-file. Có cặp record numbers để kiểm tra. |
| Reconciliation | `records_checked = valid_unique + valid_duplicates + invalid_records`. Invalid duplicates vẫn thuộc invalid; duplicate trên toàn mẫu có metric riêng. |
| Scope | Header, raw schema, size, số records, date range, event types và EOF/sample scope đều được ghi vào JSON. |
| Descriptive statistics | Finite price min/max/mean/p25/median/p75/p95/p99, zero/negative counts, Tukey IQR outliers; exact sample cardinality cho users/products/categories/brands. Outliers là mô tả, không tự đổi rule hoặc loại records. |
| Grouped metrics | Records, invalid/duplicate counts, null counts/rates và price statistics theo ngày UTC/event type. Invalid timestamps không thuộc date group; null event type có group riêng với JSON null. |
| Coverage | Ghi tháng/event types bắt buộc đã thấy hay thiếu và danh sách ngày chưa quan sát; không dùng độ phủ tháng để tuyên bố đại diện toàn dataset. |

Rule settings nằm trong `health_check` của [project config](../../../configs/project.yaml).
`NaN`/`Infinity` có thể parse thành float nhưng vẫn fail rule finite price.
Các failure counts có thể chồng nhau trên cùng record; không cộng chúng để
suy ra số invalid records. Field metrics chỉ tính records đủ 9 cột; thiếu/
thừa cột được báo riêng trong `malformed_records` và diagnostics.

Header sai, quote hỏng, encoding lỗi hoặc đọc file thất bại: exit 1, không
publish report completed. CSV đủ cấu trúc nhưng giá trị sai: report vẫn
được ghi với `health_status=fail`. `status=completed` chỉ nói việc kiểm tra
đã chạy xong. `health_status=warn` khi chỉ có optional-field warnings hoặc
duplicates; `pass` khi không thấy vấn đề trong phạm vi đã đọc. File chỉ có
header nhận `fail` với `health.no_records=true`.

Mặc định audit trả exit 0 khi đã tạo được report, kể cả data có vấn đề.
Thêm `--fail-on-issues` cho pipeline/CI để trả exit **2** khi health fail;
warnings không chặn. Raw không bị làm sạch/dedup và không sinh Silver.

## Kiểm tra và đọc kết quả

[Tests](../../../tests/ingestion/test_profile_input.py) bao phủ null, blank,
quoted/multiline CSV, giới hạn đọc, không gọi whole-file hash mặc định,
parseability/rules, price NaN/infinities/zero, BIGINT overflow, invalid
duplicates, fingerprint boundaries, warnings và exit codes.

Xem [kết quả Phase 0](phase0_results.md) cho số liệu, độ phủ, đối chiếu plan
và kết quả tests đã chạy; JSON hiện tại ở
[evidence/phase0-profile.json](../evidence/phase0-profile.json).
Các phiên bản trước nằm trong [danh mục evidence](../README.md#evidence).
Report fixture v3 local: `artifacts/profiles/phase0-fixture-profile-v3.json`.

`sample_content_sha256`
băm canonical parsed records đã đọc (không header), không phải checksum toàn
source. Validator kiểm tra count/schema/parseability/grouped metrics và
sample digest trước khi publish completed. Phase 1 dùng raw fixture và profile để
chốt contract/expected Silver/quarantine/validator bên dưới; không cần input M2/M3.

## Phase 1 — contract và fixture

[Data contract](../../../configs/data_contract.yaml) là nguồn schema/rules cho
Silver/quarantine. Study months lấy từ `configs/project.yaml`; không duy trì
hai bản study window. [Expected result](../../../tests/fixtures/bronze_expected.json)
chứa JSON biểu diễn typed rows để M1/M2/M3 đọc trước khi có Parquet.

Tại gốc `bigdata_project`, dùng `.venv` đã cài dependencies như Phase 0.
PowerShell cần `PYTHONPATH=src` vì script import module nội bộ:

```powershell
$env:PYTHONPATH = 'src'
$codeSha = git rev-parse HEAD
.\.venv\Scripts\python.exe scripts/validate_fixture.py --input tests/fixtures/bronze_fixture.csv tests/fixtures/bronze_contract_cases.csv --output artifacts/phase1 --config configs/data_contract.yaml --run-id phase1-contract-20261103 --attempt-id 01 --code-sha $codeSha
.\.venv\Scripts\python.exe -m common.manifest --manifest artifacts/phase1/run_id=phase1-contract-20261103/stage=fixture_contract/attempt_id=01/manifest.json
.\.venv\Scripts\python.exe -m pytest -q tests/ingestion tests/contracts
```

Với uv đã cài cùng lock, thay `.\.venv\Scripts\python.exe` bằng `uv run python`,
giữ nguyên arguments và output. Docker đã có `PYTHONPATH=/workspace/src`:

```powershell
$codeSha = git rev-parse HEAD
docker compose run --rm -T dev python scripts/validate_fixture.py --input tests/fixtures/bronze_fixture.csv tests/fixtures/bronze_contract_cases.csv --output artifacts/phase1 --config configs/data_contract.yaml --run-id phase1-contract-20261103 --attempt-id 01 --code-sha $codeSha
docker compose run --rm -T dev python -m common.manifest --manifest artifacts/phase1/run_id=phase1-contract-20261103/stage=fixture_contract/attempt_id=01/manifest.json
docker compose run --rm -T dev pytest -q tests/ingestion tests/contracts
```

Linux có thể dùng `PYTHONPATH=src .venv/bin/python ...`. Chỉ cần chọn một
cách chạy. Mỗi lần chạy lại dùng `--attempt-id` mới, ví dụ `02`; attempt đã
tồn tại sẽ fail thay vì overwrite. `--expected` mặc định là expected JSON
trong repo. Không sửa expected để làm test pass khi chưa review rule thay đổi.

Thành công: exit 0, in counts **40 = 18 + 2 + 20**, ghi
`fixture_result.json` và `manifest.json` trong thư mục run/stage/attempt.
Script so toàn bộ values/schema/nullability, read-back output và xác minh
manifest/checksums trước khi ghi `status=completed`. Sai expected, CSV/header/
encoding lỗi, metadata/checksum sai hoặc ghi file thất bại: exit 1, không
publish completed manifest; lỗi arguments của argparse trả exit 2.
Thư mục attempt chưa hoàn tất có thể còn lại khi I/O lỗi; chạy attempt mới.

`common.manifest` kiểm tra metadata/đối soát/checksum local; kiểm tra nội dung
fixture dùng `validate_result(actual, expected, contract)` trong script.
Timestamp JSON là ISO-8601 UTC; NaN/infinity trong parsed quarantine dùng
source text để JSON không chứa số không hữu hạn. Session trong Silver luôn
được derive; source session chỉ giữ audit/validity. Fingerprint Silver dùng
compact JSON theo contract; không so trực tiếp với digest profiling Phase 0.

Đây là kiểm chứng contract trên synthetic fixture bằng Python, giới hạn 200
records. Spark CSV/Parquet và dữ liệu thật sẽ được kiểm tra ở Phase 2.
`code_sha` lấy từ Git HEAD; cần commit thay đổi trước handoff tái lập theo SHA.
Kết quả thực tế và phần chưa kiểm tra ở [Phase 1 results](phase1_results.md).

## Phase 2 — Bronze, Silver và samples local

Chạy từ gốc repo bằng Docker Linux đã setup. [Kết quả Phase 2](phase2_results.md)
ghi output thực tế; các lệnh bên dưới là lần chạy `01`. Chạy lại cần attempt
mới và đường dẫn tương ứng; package cần output directory mới. Nếu đổi
run/attempt Silver, cập nhật `ml.source_manifest_id` trong
`configs/sampling.yaml` trước ML sample. Không sửa attempt đã hoàn tất.

```powershell
docker compose build dev
docker compose run --rm dev pytest -q tests/ingestion tests/contracts tests/processing tests/environment
docker compose run --rm quality

# Một zip source, config và dependency lock để lưu checksum/phân phối.
docker compose run --rm dev python scripts/build_job_package.py --output artifacts/phase2-package
$codeSha = git rev-parse HEAD

# Prefix bounded: 10.000 logical records/file, giữ cả hai raw sources nguyên vẹn.
docker compose run --rm dev python -m ingestion.build_samples --mode etl --input data/raw/2019-Oct.csv data/raw/2019-Nov.csv --output data/samples --config configs/sampling.yaml --run-id phase2-real --attempt-id 01
$etl = 'data/samples/run_id=phase2-real/stage=etl_sample/attempt_id=01'

docker compose run --rm dev python -m processing.bronze_to_silver --input "$etl/source-00.csv" "$etl/source-01.csv" --input-manifest "$etl/manifest.json" --output artifacts --config configs/data_contract.yaml --run-id phase2-real --attempt-id 01 --code-sha $codeSha --python-package artifacts/phase2-package/project.zip
$silver = 'artifacts/run_id=phase2-real/stage=bronze_to_silver/attempt_id=01'

docker compose run --rm dev python -m common.manifest --manifest "$silver/manifest.json"
docker compose run --rm dev python -m ingestion.build_samples --mode ml --input "$silver/silver" --source-manifest "$silver/manifest.json" --output data/samples --config configs/sampling.yaml --run-id phase2-real --attempt-id 01
```

Đọc sample từ `docker compose run --rm dev` rồi vào `python`:

```python
from common.spark import create_local_spark
spark = create_local_spark("read-silver-sample")
path = "artifacts/run_id=phase2-real/stage=bronze_to_silver/attempt_id=01/silver"
events = spark.read.parquet(path)
events.printSchema()
print(events.count())
events.groupBy("event_date", "event_type").count().orderBy("event_date", "event_type").show()
spark.stop()
```

Đường synthetic riêng, giữ lại Silver/quarantine để kiểm tra bằng mắt:

```powershell
docker compose run --rm dev python -m processing.bronze_to_silver --input tests/fixtures/bronze_fixture.csv tests/fixtures/bronze_contract_cases.csv --output artifacts --config configs/data_contract.yaml --run-id phase2-fixture --attempt-id 01 --code-sha $codeSha --python-package artifacts/phase2-package/project.zip
```

Pipeline đọc CSV theo luồng bằng `csv.reader(strict=True)` trên executor,
mỗi source một task để giữ logical multiline records. Sau kiểm tra header/
width, Spark `from_csv(PERMISSIVE, _corrupt_record)` bổ sung diagnostic trên
canonical CSV; raw fields từ parser giữ cả extra tokens. Không dùng
`split(',')` hoặc đưa toàn CSV lên driver. `multiLine` được xử lý bởi
`csv.reader`; `from_csv` nhận một logical record hoàn chỉnh. Quarantine giữ
source/record number, structural error, Spark diagnostic, parsed JSON snapshot,
raw tokens và parsed-values struct. Snapshot/diagnostic canonical không phải
bản sao byte-exact source line. Parquet giữ NaN/infinity trong parsed snapshot
để audit; JSON oracle biểu diễn chúng bằng source text.

Spark dùng UTC, safe casts, exact raw JSON fingerprint trước trim/cast;
dedup chỉ valid, rồi Window theo user/time/fingerprint với gap **>1800 giây**.
Derived session áp dụng mọi event, source session giữ riêng. Chỉ ghi
`manifest.json: completed` sau schema/type/nullability, uniqueness, date/count
read-back, checksum và đối soát. Lỗi để exit nonzero, có thể còn attempt dở;
chạy lại bằng attempt mới. Source zip checksum mô tả code thực tế của lần
chạy; Git HEAD không đại diện thay đổi chưa commit.

ETL prefix kiểm tra có cả hai study months và view/cart/purchase, rồi ghi
độ phủ ngày/type thật. Không hash toàn 14,7 GB khi chỉ trích mẫu bounded;
manifest ghi source size/mtime và SHA-256 đầy đủ hai sample files. Đây chưa
phải Bronze upload. ML kiểm tra accepted Silver manifest/checksums, lọc
study window **trước** stable `xxhash64(user_id cast string)`/`pmod`, rồi giữ
mọi event của users đã chọn trong snapshot. Không truncate để ép row count.
Muốn history toàn source cần Silver full-source ở phase sau. Input một task/
file là giới hạn đã biết; chưa thêm sharding khi chưa có pilot chứng minh cần.

### Rehearsal package/config hoàn toàn local

```powershell
docker compose run --rm -w /tmp -e PYTHONPATH= dev spark-submit --master 'local[2]' --py-files /workspace/artifacts/phase2-package/project.zip --files /workspace/artifacts/phase2-package/project.yaml /workspace/artifacts/phase2-package/cloud_smoke.py --input /workspace/data/samples/run_id=phase2-real/stage=etl_sample/attempt_id=01/source-00.csv --output /workspace/artifacts --config project.yaml --run-id phase2-package --attempt-id 01
```

Lệnh chạy từ `/tmp` với `PYTHONPATH` checkout tắt; driver import từ zip,
executor import được module nội bộ, config basename resolve qua SparkFiles.
Kết quả 10-row Parquet read/write ở `artifacts/run_id=phase2-package/`.
`local_rehearsal_passed` không chứng nhận GCS, IAM hoặc Dataproc cleanup.

### Immutable Bronze và cloud — chuẩn bị, chưa chạy

Nếu chưa có project/bucket hoặc chưa đăng nhập cloud, làm theo
[hướng dẫn GCS lần đầu trên Windows](../setup/gcs_setup.md) trước.

Uploader dùng ADC, không nhận/lưu credentials. Sau khi team chốt bucket,
chạy từ môi trường có credentials hợp lệ:

```powershell
$env:PYTHONPATH = 'src'
.venv/Scripts/python.exe -m ingestion.upload_to_gcs --input data/raw/2019-Oct.csv --bucket $bucket --object bronze/2019-10/2019-Oct.csv --source-month 2019-10 --output artifacts --run-id bronze-source --attempt-id 01
```

Upload hash **toàn file**; cùng SHA-256/bytes skip, khác nội dung fail,
`if_generation_match=0` chống race overwrite. Mỗi manifest ghi URI, generation,
SHA-256, bytes, tháng và thời gian; không có overwrite flag. Retry cùng file
có attempt manifest mới. Tests new/retry/collision/missing/empty/race dùng mock;
chưa chứng minh hành vi GCS thật.

Trước smoke thật cần project/region/bucket, ADC/IAM, budget, image
`2.2.88-debian12` được region hỗ trợ và dependency lock có trên mọi node.
Upload zip/config/job/lock vào URI immutable bằng uploader; dependency lock
không nằm bên trong zip. Node setup phải cài lock bằng
`python -m pip install --require-hashes -r common.txt` và kiểm tra tương thích
runtime. Driver submit qua `--py-files <project.zip>` và
`--files <project.yaml>`, truyền `--config project.yaml`. Input chỉ là tiny
ETL sample. Cần một cluster mới, labels project/run, idle/max-age/timeout,
cleanup trong success/failure/interruption và list/describe chứng minh cluster
absent. Chưa tạo runner/lifecycle của Phase 3 trong task local này.

Cloud job chỉ ghi `job_completed_cleanup_pending`. Operator phải lưu job ID,
cluster settings/runtime, GCS read-back và deletion/absence proof riêng mới
được đóng cloud smoke. User đã chọn hoàn thành local trước ngày 04/11/2026;
không có GCS upload, cluster hoặc chi phí cloud trong lần chạy này.

API tham khảo: [Spark CSV](https://spark.apache.org/docs/3.5.3/sql-data-sources-csv.html),
[GCS upload preconditions](https://docs.cloud.google.com/storage/docs/uploading-objects),
[Dataproc cluster flags](https://docs.cloud.google.com/sdk/gcloud/reference/dataproc/clusters/create).

## Phase 3 — runner local, retry và cleanup

[Runner](../../../scripts/run_pipeline.py) chạy cố định `bronze_to_silver` →
`analytics` → `ml`; không có DAG/plugin/auto-retry. Cấu hình mặc định
[pipeline.yaml](../../../configs/pipeline.yaml) dùng ba lệnh fixture nhỏ,
ghi rõ `synthetic_commands_not_end_to_end`. Chỉ kiểm chứng orchestration,
không thay code nghiệp vụ M2/M3. Billing chưa cần cho các lệnh local này.

### Chạy từ clone có fixture, không cần raw dataset

Tại gốc repo, sau khi cài runtime Docker hiện có. Các path/attempt dưới đây
dành cho lần chạy mới; thư mục package/attempt đã có phải chọn tên mới.

```powershell
docker compose run --rm dev pytest -q tests/infrastructure
docker compose run --rm quality

# Tạo input manifest từ hai CSV synthetic có sẵn, giữ riêng với sample thật.
docker compose run --rm dev python -m ingestion.build_samples --mode etl --input tests/fixtures/bronze_fixture.csv tests/fixtures/bronze_contract_cases.csv --output artifacts/phase3-input --config configs/sampling.yaml --run-id phase3-fixture-input --attempt-id 01
$inputManifest = 'artifacts/phase3-input/run_id=phase3-fixture-input/stage=etl_sample/attempt_id=01/manifest.json'

docker compose run --rm dev python scripts/build_job_package.py --output artifacts/phase3-reproduce-package
$codeSha = git rev-parse HEAD

docker compose run --rm dev python scripts/run_pipeline.py --input $inputManifest --output artifacts/phase3-reproduce --config configs/pipeline.yaml --run-id phase3-demo --attempt-id 01 --code-sha $codeSha --python-package artifacts/phase3-reproduce-package/project.zip
```

Exit 0 khi cả ba stage được chấp nhận và cleanup đạt; exit 1 khi command,
provenance, validator hoặc cleanup lỗi; Ctrl+C/SIGTERM có thể xử lý thì exit
130 và lưu `interrupted`. Summary ở
`artifacts/phase3-reproduce/run_id=phase3-demo/stage=pipeline/attempt_id=01/pipeline_summary.json`.
Stdout/stderr của mỗi stage/validator ở thư mục `logs/` cùng attempt summary.
Các stage có output/manifest riêng cùng root theo
`run_id=<id>/stage=<name>/attempt_id=<id>/`. Không ghi đè attempt cũ.

Runner kiểm tra checksum input selection và các file được chọn trước khi
chạy. Silver bắt buộc qua ETL reconciliation và validator trước consumers.
Analytics và ML đọc cùng exact Silver path/manifest; analytics lỗi vẫn thử
ML, ML lỗi vẫn giữ analytics đã đạt. Summary ghi exit code, lỗi, duration,
counts của owner và accepted manifest URI/SHA-256; không tự điền counts ML.

### Retry riêng stage lỗi

Để diễn tập ML fail, copy `configs/pipeline.yaml` vào một file local dưới
`artifacts/`, rồi thêm `--fail` vào cuối **command của ML**. Chạy attempt `01`
với config đó; runner trả 1 nhưng Silver/analytics đã đạt vẫn có accepted
manifests. Dùng run ID riêng `phase3-retry-demo` cho lượt lỗi này để không
trùng lượt success phía trên. Sửa lỗi bằng cách dùng lại config mặc định,
chạy attempt `02`:

```powershell
docker compose run --rm dev python scripts/run_pipeline.py --input $inputManifest --output artifacts/phase3-reproduce --config configs/pipeline.yaml --run-id phase3-retry-demo --attempt-id 02 --code-sha $codeSha --python-package artifacts/phase3-reproduce-package/project.zip --reuse-summary artifacts/phase3-reproduce/run_id=phase3-retry-demo/stage=pipeline/attempt_id=01/pipeline_summary.json
```

`--reuse-summary` là lựa chọn tường minh của người chạy: stage đã có accepted
manifest được kiểm tra lại; stage chưa đạt mới chạy bằng attempt mới. Chỉ
reuse cùng run ID, code SHA, contract version, config/file/package checksums,
input manifest và định nghĩa command/validator. Owner validator phải pass;
output bytes và namespace phải còn hợp lệ. Mismatch báo fail, không tự bỏ
qua kiểm tra hoặc âm thầm tính lại. Pipeline config có thể đổi phần stage
lỗi; các định nghĩa stage được reuse phải giữ nguyên. Final summary trỏ trực
tiếp tới Silver/analytics attempt cũ và ML attempt mới, không copy/ghi đè chúng.

Input `--input` của runner là **manifest**, không phải CSV/Parquet trực tiếp.
Root nhận selection manifest có `output_checksums`, hoặc một Bronze upload
manifest có `source`. Snapshot nhiều source phải chốt danh sách URI/checksum
trong selection manifest trước. Không dùng pointer `current`.

Silver nhận cả hai dạng manifest trên, đối chiếu đủ URI/SHA-256/bytes với
toàn bộ `--input` trước khi tạo attempt. Các metadata upload như `generation`
và `upload_status` vẫn nằm trong Bronze manifest; chúng không làm sai phép
đối chiếu file. Thiếu một source đã khai báo hoặc sai checksum/size thì fail.

### Ghép Silver thật và chuẩn bị module của owner

Các command prefix/validator trong YAML là danh sách arguments, không phải
shell string. Runner bổ sung `--input --input-manifest --output --config
--run-id --attempt-id --code-sha`, và `--python-package` khi được cung cấp.
M2/M3 cung cấp command/validator và contract version của mình khi sang Phase 4.
Validator nhận `--manifest <accepted-manifest-uri>`, kiểm tra nghiệp vụ riêng
và trả nonzero khi lỗi. Không dùng validator fixture để chứng nhận ML/analytics thật.

Để chạy Silver thật trên fixture, ở bản copy config local đổi riêng stage
`bronze_to_silver`: `command: [python, -m, processing.bronze_to_silver]` và
`config: configs/data_contract.yaml`; giữ validator `python -m common.manifest`
và `files: [configs/project.yaml]`. Chọn scope
`real_spark_silver_with_fixture_consumers_not_end_to_end`. Lượt đã chạy ở
`artifacts/phase3-final/runs/run_id=phase3-real-silver/` có **40 = 18 + 2 + 20**;
analytics/ML trong lượt này vẫn là fixture commands.

### Dataproc lifecycle — code có, mới kiểm chứng bằng mock

`execution: dataproc` dùng một cluster cho các stage cần chạy; nếu mọi stage
được reuse hợp lệ thì không tạo cluster. Trước create, runner từ chối tên đã
tồn tại. Mỗi invocation gắn ownership token riêng; chỉ xóa cluster mang token
đó. `finally` xử lý success/failure/interruption và partial create. Delete
được gọi một lần, sau đó poll list để chứng minh absent. Lỗi cleanup lưu
project/region/cluster cần xử lý và thông báo M1/M3 qua stderr; không tự gửi
email/Slack. Cluster biến mất ngoài dự kiến cũng làm pipeline fail.

Chưa có config cloud runnable vì billing/IAM/smoke Phase 2 còn pending. Trước
khi bật mode cloud, cần copy config vào file được chốt cho run và cung cấp:

| Nhóm | Fields bắt buộc |
|---|---|
| Resource chung | `shared_config` tham chiếu `configs/project.yaml`; project ID, region và bucket lấy từ `cloud` trong file chung. Giá trị lặp lại khác file chung bị từ chối |
| Cluster | `cloud.cluster`, `service_account`, `subnet`, `machine_type`, `image_version`, `workers` (0 cho smoke single-node hoặc 2 cho đường cluster hiện tại) |
| Thời gian | `cloud.timeout_seconds`, `max_age_seconds` (>=600), `max_idle_seconds` (>=300), `absence_checks`, `absence_poll_seconds` (0–30), `timing_basis` giải thích smoke/pilot + margin |
| Dependency | `cloud.initialization_action` và `dependency_lock`: `{uri: gs://..., sha256: ...}`; init action phải đọc metadata `requirements_uri`, cài đúng lock trên driver/executors và đã được smoke kiểm tra |
| Stage | `job`, `config`, `files`: refs GCS có checksum; `contract_version` và owner validator phù hợp; `files` của Silver phải có `project.yaml` |
| Package/output | `--python-package` là zip GCS đã chốt, `--output` là GCS root được duyệt; input refs tương ứng GCS |

Giữ region/resource cùng cấu hình team. Network private được truyền qua
`--subnet --no-address`; subnet phải có đường truy cập Google APIs/dependencies
phù hợp trước run. Runner không tạo IAM/network hoặc tự bật billing. Job dùng
`--py-files`/`--files`, truyền config basename và lưu job ID khi CLI trả được;
stdout/stderr giữ bằng chứng lỗi khi submission không trả JSON job ID.
Silver có thêm hai optional flags `--config-uri --shared-config-uri`: so bytes
config đã phân phối với URI gốc rồi ghi URI gốc trong manifest, không publish
đường dẫn tạm trên driver. CLI Phase 2 local giữ nguyên khi không thêm flags.

Không có timeout nào đảm bảo cleanup nếu máy bị tắt hoặc process bị force-kill;
idle/max-age là fallback, còn `finally` và absence proof là đường cleanup
chính. Tests Linux Docker kiểm tra external SIGTERM; Windows kiểm tra timeout
và interruption tại ranh giới command bằng mock, không nhận forceful SIGTERM
là graceful cleanup. Chưa ghi nhận Dataproc cleanup thật hoặc backup drill M2.

Kết quả/evidence và mọi output đã lưu ở [Phase 3 results](phase3_results.md).

## Handoff Silver local M1 → M3

[Handoff record](silver_m3_handoff.md) giữ counts/schema, review M1, limitation,
archive SHA-256 và phần cloud/consumer acceptance còn pending.

### M1 chuẩn bị archive

Chạy tại repo root bằng `.venv` đã cài requirements. Input phải là completed
Silver manifest dùng paths repo-relative và upstream `etl_sample` manifest.
Output là một thư mục mới; retry build chọn tên khác. Với run Phase 2 đã có:

```powershell
$env:PYTHONPATH = 'src'
.venv/Scripts/python.exe scripts/build_silver_handoff.py --manifest artifacts/run_id=phase2-real/stage=bronze_to_silver/attempt_id=01/manifest.json --project-config-snapshot artifacts/phase2-package/project.yaml --output artifacts/handoffs/silver-m3-20261111
```

Builder kiểm tra checksum/size trước copy, giữ nguyên manifest/config/source
bytes và archive paths; chỉ copy bounded sample, không mở raw sources nhiều GB.
`--project-config-snapshot` chỉ thay nguồn copy cho `configs/project.yaml`
trong snapshot riêng và phải khớp checksum đã ghi. Bỏ flag nếu config checkout
vẫn đúng identity của run. Builder không chạy lại ETL hoặc sửa manifest cũ.

Output gồm `snapshot/`, `silver-handoff.zip` và `bundle.json` có archive checksum.
Gói đã tạo nằm local và được Git ignore; chuyển riêng zip cho M3 qua kênh team
cho phép, không commit dataset. Chưa có bằng chứng chuyển/nhận chỉ từ bước build.

### M3 nhận archive và kiểm tra

Tại repo root với runtime Docker đã setup. Đặt zip đã nhận tại `$bundleZip`,
so SHA-256 với handoff record qua kênh đáng tin cậy trước khi giải nén. Dùng
destination mới, không giải nén lên configs của checkout:

```powershell
$bundleZip = 'artifacts/handoffs/silver-m3-20261111/silver-handoff.zip'
(Get-FileHash -Algorithm SHA256 -LiteralPath $bundleZip).Hash.ToLower()
Expand-Archive -LiteralPath $bundleZip -DestinationPath 'artifacts/handoffs/m3-received'
docker compose run --rm -T -w /workspace/artifacts/handoffs/m3-received -e PYTHONPATH=/workspace/src dev python -m common.manifest --manifest artifacts/run_id=phase2-real/stage=bronze_to_silver/attempt_id=01/manifest.json
```

Validator resolve relative paths từ root archive để dùng đúng config snapshot
lịch sử. Command ở root checkout với config mới sẽ từ chối checksum; không sửa
manifest để né kiểm tra. M3 có thể đọc lại Parquet bằng cùng check producer:

```powershell
@'
from common.storage import read_json
from common.data_contract import load_contract
from common.spark import create_local_spark
from processing.bronze_to_silver import validate_outputs
m = read_json('artifacts/run_id=phase2-real/stage=bronze_to_silver/attempt_id=01/manifest.json')
s = create_local_spark('m3-silver-handoff')
try:
    root = m['output_uri']
    silver = s.read.parquet(root + '/silver')
    quarantine = s.read.parquet(root + '/quarantine')
    validate_outputs(silver, quarantine, m['counts'], load_contract(m['config']['uri']))
    print(m['counts'])
    silver.printSchema()
finally:
    s.stop()
'@ | docker compose run --rm -T -w /workspace/artifacts/handoffs/m3-received -e PYTHONPATH=/workspace/src dev python -
```

Input analytics là thư mục Silver và exact completed manifest trong root nhận,
không phải CSV raw sample. Consumer checks/RFM/funnel vẫn do M3 thực hiện;
ghi acknowledgement và output identity riêng. Chưa có analytics CLI tương thích
runner hoặc Firestore thật thì không đánh dấu Phase 4 end-to-end completed.

## Phase 4 — phần M1 cho sample local

Scope hiện hành theo SCOPE-001: pipeline sample local trước, cloud chỉ dùng
sample đủ minh chứng khi được triển khai; không tự scan/upload toàn source hoặc
bắt buộc ~1M để đóng demo. Lệnh dưới đây dùng lại **hai CSV prefix nhỏ đã có**.
Các output roots phải mới; thay run/attempt/output nếu đã tồn tại.

### Tạo lại input và chạy Silver bằng code hiện tại

```powershell
docker compose run --rm -T dev python scripts/build_job_package.py --output artifacts/m1-sample-reproduce/package
docker compose run --rm -T dev python -m ingestion.build_samples --mode etl --input data/samples/run_id=phase2-real/stage=etl_sample/attempt_id=01/source-00.csv data/samples/run_id=phase2-real/stage=etl_sample/attempt_id=01/source-01.csv --output artifacts/m1-sample-reproduce/input --config configs/sampling.yaml --run-id m1-local-input --attempt-id 01
$inputManifest = 'artifacts/m1-sample-reproduce/input/run_id=m1-local-input/stage=etl_sample/attempt_id=01/manifest.json'
$sampleRoot = 'artifacts/m1-sample-reproduce/input/run_id=m1-local-input/stage=etl_sample/attempt_id=01'
$codeSha = git rev-parse HEAD
docker compose run --rm -T dev python -m processing.bronze_to_silver --input "$sampleRoot/source-00.csv" "$sampleRoot/source-01.csv" --input-manifest $inputManifest --output artifacts/m1-sample-reproduce/runs --config configs/data_contract.yaml --run-id m1-local-silver --attempt-id 01 --code-sha $codeSha --python-package artifacts/m1-sample-reproduce/package/project.zip
docker compose run --rm -T dev python -m common.manifest --manifest artifacts/m1-sample-reproduce/runs/run_id=m1-local-silver/stage=bronze_to_silver/attempt_id=01/manifest.json
```

Selection mới ghi config hiện dùng và hash hai CSV nhỏ; raw source gốc không
được mở trong các lệnh trên. Silver nay cũng nhận Bronze upload manifest có
`source` (URI/SHA-256/bytes), kể cả metadata generation/upload_status bổ sung.
Thiếu/thừa source, checksum hoặc size sai đều fail trước tạo output attempt.
Package checksum và runner/driver checksums cần lưu cùng evidence nếu code
chưa commit: HEAD khi đó không tự đại diện thay đổi trong working tree.

Để lặp kiểm tra Silver, chạy cùng command/input/config với attempt `02`, rồi
đối chiếu counts và giá trị hai chiều, gồm fingerprints/session/date partitions.
Tên part files/Parquet bytes giữa hai attempt không phải tiêu chí semantic
repeatability. Kết quả đã kiểm chứng nằm trong [Phase 4 M1 results](phase4_results.md).

### Nối serving và retry load riêng

Runner mặc định vẫn có ba stage `bronze_to_silver` → `analytics` → `ml`.
Khi nhận CLI/config/validator đúng contract từ M3, thêm `stages.serving` với
cùng năm keys: `command`, `validator`, `config`, `files`, `contract_version`.
Chỉ hỗ trợ serving trong `execution: local` ở scope hiện tại.

- Analytics và ML cùng nhận Silver; serving chỉ nhận exact accepted **ML**
  manifest/root. M3 resolve top-K/fallback từ receipt đó, không lấy mutable pointer.
- Silver hoặc ML fail/validator fail thì serving blocked. Analytics fail vẫn
  thử ML và serving nếu ML đạt; overall run vẫn fail do analytics là stage bắt buộc.
- Serving fail hoặc validator fail làm overall run fail; các accepted manifests
  trước đó được giữ lại. Sửa stage serving, dùng attempt mới và `--reuse-summary`
  trỏ summary lỗi để chỉ chạy lại serving. Code/contract/config/files/package/
  input identities và owner validators của stages reuse vẫn phải khớp.
- Accepted ML hợp lệ không bị chạy lại khi retry serving. Spark stage subprocess
  đã kết thúc trước khi gọi serving; không tạo cluster cho đường local.
- Summary ba stage cũ vẫn đọc được; thêm serving vào lần chạy mới sẽ reuse
  các stages hợp lệ và thực thi serving mới sau ML.

Marker commands trong `tests/fixtures/pipeline_stage.py` chỉ dành cho acceptance
tests/rehearsal của M1. Không dùng chúng làm validator analytics/ML/Firestore thật.
Không publish config "end-to-end" với entry points chưa có hoặc manifests chưa
đủ fields. Config tích hợp thật sẽ chốt khi M2/M3 bàn giao interfaces phù hợp.

### Input consumer còn chờ

M1 đã có data/runtime/runner và local retry. Để chạy toàn bộ đường nghiệp vụ:

1. M2 đưa `models.run_ml`, validator và config graph vào checkout tích hợp.
2. M3 cung cấp analytics CLI/shared manifest/validator, với attempt độc lập Silver.
3. M3 cung cấp serving local/emulator CLI/client/validator tiêu thụ export M2.
4. M2/M3 chốt K, same-version fallback và served-user scope; không cắt evaluation
   users theo serving cap. Sau đó M1 nối config thật và chạy owner validators.

Chưa có các input này thì chỉ đóng phần M1 đã kiểm chứng. Cloud project/IAM/
billing/Dataproc không là blocker cho các bước local ở mục này.

### Development cohort từ raw CSV — opt-in

`--mode cohort` dùng [config riêng](../../../configs/cohort.yaml), giữ nguyên
config/behavior của các mode `etl` và `ml`. Đây là đường tạo raw input nhỏ cho
Silver, không phải ML preparation hoặc readiness/training của M2.

```powershell
docker compose run --rm -T dev python -m ingestion.build_samples --mode cohort --input data/raw/2019-Oct.csv data/raw/2019-Nov.csv --output data/samples --config configs/cohort.yaml --run-id dev-cohort --attempt-id 01
```

**Chỉ chạy command trên khi chủ động tạo cohort thật:** nó đọc hết các CSV được
chỉ định, không lấy prefix và không dừng ở một số rows nhất định. Lượt CSV thật
ngày 16/11/2026 đã hoàn tất; xem [kết quả](phase4_results.md#kiểm-chứng-cohort-trên-csv-thật--16112026)
và [evidence](../evidence/cohort-real-validation.json). Quét nguồn mất khoảng
33 phút trên local[2]; các bước Silver/ML sau đó chỉ đọc cohort nhỏ.

Mode này lọc **[study_start, study_end_exclusive) UTC**, canonicalize positive
BIGINT user ID để dùng cùng `xxhash64`/`pmod` như ML sampling hiện có, rồi giữ
mọi event của users đã chọn trong window. Nó không xem event type/purchase label
để chọn user và không cắt history theo row limit. Parser CSV chuẩn giữ quoted
comma/newline; selection key không xác định được làm stage fail, không bị bỏ
qua âm thầm. Các data rules còn lại tiếp tục do Silver xử lý.

Output ở `run_id=dev-cohort/stage=development_cohort/attempt_id=01/`: `raw/*.csv`
giữ đúng 9 raw fields, cùng completed selection `manifest.json`. Manifest ghi
sampling policy, source size/mtime/checksum scope, sampler/config identity,
selected counts/dates và SHA-256 các CSV output. Chỉ cache cohort đã chọn;
source gốc không bị sửa và không hash lại toàn file. History chỉ được cam kết
trong **các source đã cung cấp**, không tự suy ra đó là toàn dataset.

Lấy exact CSV URIs từ `output_checksums` để truyền cho
`processing.bronze_to_silver`, cùng selection manifest qua `--input-manifest`;
không đưa raw cohort trực tiếp cho ML stage đang yêu cầu typed Silver.
Bucket ratio trong config là điểm khởi đầu, chưa bảo đảm eligible users/scoring
workload. Sau Silver vẫn cần kiểm tra bằng protocol/code M2. Lượt đã chạy đạt
eligibility và train/scoring guards, nhưng chỉ có 1 evaluation user; đó là bằng
chứng kỹ thuật, chưa đủ kết luận chất lượng dự đoán hoặc Phase 4 end-to-end.

Với output thật đã có, lệnh Silver đã chạy là:

```powershell
$selectionPath = 'data/samples/run_id=dev-cohort-real-20261116/stage=development_cohort/attempt_id=01/manifest.json'
$selection = Get-Content -LiteralPath $selectionPath -Raw | ConvertFrom-Json
$csvInputs = @($selection.output_checksums | ForEach-Object { $_.uri })
docker compose run --rm -T dev python -m processing.bronze_to_silver --input @csvInputs --input-manifest $selectionPath --output artifacts/cohort-real-20261116/runs --config configs/data_contract.yaml --run-id cohort-real-20261116 --attempt-id 01 --code-sha 37a08aef038756eca3503591d2e6717f496909e1 --python-package artifacts/cohort-real-20261116/package/project.zip
```

Đây là command lưu lại lượt đã chạy, không ghi đè attempt khi chạy lại. Package
ở path trên được tạo bằng `scripts/build_job_package.py`; checksum trong evidence
xác định working tree có sampler chưa commit. Dùng run/attempt/output mới cho
lượt tiếp theo.
