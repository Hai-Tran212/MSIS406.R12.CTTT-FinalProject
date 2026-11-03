# Phase 0–1 — profiling, contract và fixture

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
