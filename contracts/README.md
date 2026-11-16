# Hợp đồng chung giữa các module

Trích quy tắc từ general plan mục 9 và cooperation plan mục 5/8. M1 đã có [data contract v1](../configs/data_contract.yaml), [fixture/expected results](../tests/fixtures/README.md) và validator local cho Phase 1. Contract đang **pending_consumer_review**; chưa ghi nhận M2/M3 review hoặc freeze contract chung. Contracts của các module khác vẫn do owner triển khai.

## 1. CLI và config

Mỗi executable stage cung cấp giao diện tương đương:

```text
<stage-command> --input <uri> --output <uri> --config <file-or-uri> --run-id <id> --attempt-id <id>
```

Phase 1 có `scripts/validate_fixture.py` dùng đủ năm arguments trên và thêm `--code-sha`; lệnh cụ thể ở [runbook](../docs/person1/ingestion/runbook.md#phase-1--contract-và-fixture). Đây là oracle cho fixture nhỏ, chưa phải Silver stage. Stage logic nhận/trả DataFrame hoặc plain data; wrapper I/O mới đọc/ghi cloud. Dùng [quy tắc config](../configs/README.md) thống nhất. Không dùng đường dẫn máy người submit làm đường dẫn trên Dataproc driver; M1 phân phối package/config có version và checksum.

Phase 2 có `python -m processing.bronze_to_silver` theo cùng CLI, thêm
`--code-sha`, `--python-package` và `--input-manifest` khi đọc selection đã chốt.
Manifest được publish sau Parquet read-back/schema/counts và ghi checksum
toàn bộ data files. `common.manifest` xác minh metadata/checksums local;
schema/count read-back nằm trong `processing.bronze_to_silver.validate_outputs`.
Lệnh và namespace tại [runbook Phase 2](../docs/person1/ingestion/runbook.md#phase-2--bronze-silver-và-samples-local).

## 2. Quy tắc dữ liệu phải thống nhất

- Thời gian xử lý là **UTC**; scope dữ liệu là **October–November 2019** theo plan. Cutoff ML, RFM reference date và thresholds phải freeze trong config riêng được review.
- Raw CSV có đúng chín trường theo thứ tự trong [data contract](../configs/data_contract.yaml). File này là nơi định nghĩa field/type/nullability, parser, UTC, error precedence, fingerprint và session; không tách CSV bằng dấu phẩy đơn thuần.
- Silver giữ raw session ở `source_user_session`; `user_session` là session suy ra nhất quán theo gap 30 phút. Timestamp bằng nhau phân thứ tự bằng `event_fingerprint`; chỉ hứa ổn định trên cùng input snapshot.
- Đối soát: `raw_count = silver_count + duplicates_removed_count + quarantine_count`.
- Analytics đọc Silver trực tiếp: `gold/user_rfm` một dòng/purchasing user; `gold/daily_funnel` có grain `event_date, category_code`. Frequency dùng purchase sessions suy ra; monetary là purchase-event value theo giả định dataset.
- ML đọc Silver trực tiếp, không phụ thuộc output analytics. Train chỉ dùng train-window events. ALS/popularity dùng cùng labels/candidates/seen-item policy/K/evaluation users. M2 freeze final-test window/checksum ở W1 và không dùng test quality để lựa chọn trong W2/W3.
- Serving export `ml/top_k_serving`: một dòng/raw user, gồm `user_id`, `model_version`, `k_requested`, `k_effective`, `recommendations`. Array có raw `product_id`, `rank`, `score`; rank liên tiếp `1..k_effective`, item không trùng, `k_effective = min(K, eligible candidate count)`.
- M3 đọc versioned top-K và popularity fallback cùng version; validate xong mới đổi `model_registry/active`. Giữ version cũ để rollback.

## 3. Namespace chung trên GCS

```text
bronze/events/source_month=YYYY-MM/*.csv.gz
silver/events/run_id=<id>/attempt_id=<id>/event_date=YYYY-MM-DD/*.parquet
quarantine/events/run_id=<id>/attempt_id=<id>/*.parquet
gold/<table>/run_id=<id>/attempt_id=<id>/*.parquet
ml/<artifact>/model_version=<id>/attempt_id=<id>/*.parquet
```

Thêm `gs://<approved-bucket>/` phía trước khi dùng cloud. Bronze bất biến: cùng checksum thì skip, khác checksum trên cùng object name thì fail. Retry dùng `attempt_id` mới; không ghi đè attempt cũ. Downstream lấy exact URI từ completed manifest; không dùng con trỏ `current` làm reproducibility input.

## 4. Manifest bàn giao

[Manifest template](stage_manifest.template.json) giữ `status=template`; không được tiêu thụ như output thành công. M1 có [hàm và CLI validator](../src/common/manifest.py) cho `fixture_contract` và `bronze_to_silver`. Các stage khác bổ sung validator của owner khi triển khai; Phase 1 không xây framework nhiều loại manifest.

Manifest thành công cần `status=completed`, stage, run/attempt IDs, code SHA, contract version, input manifest/checksum, config checksum, output URI/checksums, counts và duration. Lỗi exit non-zero; output lỗi/chưa hoàn tất không bàn giao. Tái sử dụng stage chỉ khi code/contract/input/config khớp và validator vẫn pass.

Phân biệt các count ETL input, Silver/quarantine/duplicates, train users/products/interactions, evaluation users/missing predictions, generation users, served users và Firestore write/read-back. Không dùng một count thay cho tất cả.

Quy ước M1 đã chạy local:

- `input_manifests` là danh sách `{uri, sha256}` của manifest upstream. Root fixture không có upstream nên dùng `[]`; `input_sources` ghi `{uri, sha256, bytes}` cho raw fixture, expected result và shared config được đọc.
- `config` có `{uri, sha256}`; `output_checksums` không rỗng, mỗi phần tử có `{uri, sha256, bytes}`. Checksum là SHA-256 toàn file. Đường dẫn local resolve từ working directory gốc repo.
- `python_package=null` dành cho fixture local; cloud stage phải ghi URI/checksum package khi Phase 2 triển khai phân phối code. `code_sha` là full Git SHA; thay đổi chưa commit chưa được SHA đó đại diện.
- M1 bắt buộc bốn count số nguyên không âm: `etl_input_events`, `silver_events`, `duplicates_removed`, `quarantine_events`, cùng phương trình đối soát. Không bắt M1 điền counts ML/serving.
- CLI `python -m common.manifest --manifest <path>` kiểm tra metadata, đối soát và checksum/size file local. Nó không xác nhận nội dung nghiệp vụ hoặc đọc GCS/Parquet. Nội dung fixture được `validate_result` đối chiếu đầy đủ với expected result trước khi ghi completed manifest.

Phase 3 giữ `validate_manifest`/`validate_local_files` cho M1 và thêm
`validate_stage_metadata` (provenance dùng chung) cùng `validate_artifacts`
(checksum/size local hoặc GCS). CLI M1 nay đọc được manifest GCS; vẫn kiểm tra
ETL reconciliation và không thay validator nghiệp vụ của owner. Không bắt
ML/analytics khai báo bốn ETL counts của M1.

Runner dùng namespace `run_id=<id>/stage=<name>/attempt_id=<id>`, giống stage
Silver đã chạy ở Phase 2. Pipeline summary có statuses và accepted manifest
refs cho đúng ba stage Silver/analytics/ML, kể cả khi overall run failed.
Retry phải chỉ tới summary cũ, giữ run ID và dùng attempt mới. Reuse chỉ nhận
stage completed/reused có code/contract/config/input/package/command khớp,
checksum hợp lệ và owner validator pass. Không dùng failed manifest hoặc
mutable pointer. [Runbook](../docs/person1/ingestion/runbook.md#phase-3--runner-local-retry-và-cleanup)
giữ CLI chi tiết và giới hạn rehearsal.

## 5. Ownership và acceptance

Trong local mode, runner có optional stage `serving` sau ML. `--input` là ML
output root, `--input-manifest` là exact accepted `ml` receipt; owner dùng receipt
đó để resolve top-K/popularity cùng version. Stage dùng shared metadata/namespace
và owner validator như các stage còn lại. Khi serving fail, run fail nhưng ML
hợp lệ giữ nguyên; retry attempt mới với summary cũ chỉ chạy lại serving. Contract
và validator nghiệp vụ serving vẫn do M3 cung cấp, M1 không thay bằng marker tests.

| Ranh giới | Producer | Consumer / người xác nhận | Fixture chính |
|---|---|---|---|
| Bronze → Silver | M1 | M1; M2/M3 review field cần dùng | `bronze_fixture` |
| Silver → ML | M1 | M2 | `silver_ml_fixture` do M2 viết |
| Silver → analytics | M1 | M3 | `silver_fixture` do M3 viết |
| Top-K/popularity → serving | M2 | M3 | M3 định nghĩa nhu cầu, M2 cung cấp export example |

Mỗi contract cần field/type/nullability, ngữ nghĩa, timezone, grain/uniqueness, ordering, scope/version, error behavior, fixture/expected result/validator và reviewer. Checklist chi tiết ở [fixtures](../tests/fixtures/README.md). Handoff dùng [mẫu bàn giao](../docs/handoff_template.md).

M2 đã có draft [evaluation protocol](../configs/evaluation_protocol.yaml) và
[Silver ML fixture/expected/validator](../docs/ml/protocol.md) cho M02. Bản này
chỉ kiểm chứng synthetic contract; M1 input compatibility và M3 semantic review
còn chờ. [Spark development preparation](../docs/ml/preparation.md) có receipt
`ml_preparation` riêng và hàm `models.prepare_training_data.validate_preparation_manifest`;
không dùng validator manifest M1 để chấp nhận receipt ML.

[Popularity development](../docs/ml/popularity.md) tiêu thụ completed preparation
manifest; receipt `popularity_development` được kiểm tra bởi
`models.run_popularity.validate_popularity_manifest`. Predictions dùng indexed
IDs nội bộ, chưa phải raw-ID serving export.

[ALS local comparison](../docs/ml/als.md) cũng tiêu thụ preparation và dùng cùng
evaluator. Receipt `als_development` được kiểm tra bởi
`models.run_als.validate_als_manifest`, gồm model metadata/factor checksums cùng
predictions/metrics của ALS và popularity. Không mở final-test mode.

[Raw-ID serving export](../docs/ml/serving_export.md) thêm receipt
`serving_export`, bảng per-user `top_k_serving` và một global
`popularity_fallback` row cho cùng `model_version`. Consumer metadata/byte checks
dùng `models.export_serving.validate_serving_manifest`; raw-table checks dùng
`models.serving_export.validate_serving_tables`, không cần indexed mappings hoặc
training labels. Producer recheck đầy đủ provenance trước publish. Contract và
fixture này còn chờ M3 review; chưa activation/consumer acceptance.

[ML runner adapter](../docs/ml/runner_integration.md) xuất outer receipt
`stage=ml` theo shared metadata/namespace, kèm đủ distributed config references
và optional package identity. Owner validator CLI là
`python -m models.run_ml --manifest <path>`. Ba child receipts giữ nguyên stage
nghiệp vụ và nằm trong outer attempt; raw serving schema cho M3 không đổi.
