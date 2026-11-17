# Development ML preparation — Spark và Parquet

M2 có stage temporal preparation theo [protocol M02](protocol.md).
Local vẫn là mặc định; [GCS/config route](remote_io.md) là phần bổ sung được
kiểm chứng bằng transport mô phỏng, chưa phải live cloud acceptance.
Stage chưa huấn luyện model, chưa chạy real-data integration và không có chế
độ final test. Protocol/consumer acceptance vẫn chờ M1/M3 review.

## Intuition, schema và pipeline

[Transformations](../../src/models/preparation.py) chỉ học user/item eligibility
từ positive train interactions. Purchase tương lai tạo labels, không quay lại
thay đổi preferences hoặc mappings. Source session thiếu/invalid vẫn là audit;
không dùng flag này để loại ML events hợp lệ.

Input chứa đầy đủ typed Silver fields từ contract M1. Stage kiểm tra schema,
required values, UTC/date consistency và fingerprint uniqueness; không silently
clean hoặc deduplicate Silver lần nữa.

```text
Silver development files -> validate -> split train / holdout
train -> positive weights -> aggregate -> validate preferences -> sorted ID maps
holdout purchases -> distinct raw pairs -> cold counts -> warm labels -> users
five tables -> immutable Parquet attempt -> read-back -> completed ML manifest
```

| Output | Grain / schema |
|---|---|
| `train_interactions` | Một positive pair: `user_idx int, item_idx int, preference double` |
| `user_mapping` | Một train user: `user_id BIGINT, user_idx int` |
| `item_mapping` | Một candidate: `product_id BIGINT, item_idx int` |
| `development_labels` | Một eligible user: `user_idx int, relevant array<int>` |
| `evaluation_users` | Một eligible user: `user_idx int`, freeze trước predictions |

ID maps sort raw IDs trên train-only tables; raw IDs lớn hơn int32 vẫn được
giữ ở mapping. Implementation dùng global window trên narrow ID tables, cache
và release các frame dùng lại. Cần đo sort/shuffle/spill ở pilot; fixture không
xác nhận khả năng chạy full source. Không collect interactions hoặc ID maps về
driver; chỉ collect aggregate diagnostics.

## Ranh giới đọc dữ liệu và provenance

[CLI/I/O](../../src/models/prepare_training_data.py) nhận Silver root và completed
`bronze_to_silver` manifest của M1. Nó đối chiếu root/version và chọn exact
Parquet files có `event_date` trong development range trước khi Spark mở file.
Outer bounds phải là UTC midnight để file-level partition selection giữ đúng
ranh giới. CLI mặc định nhận local paths; GCS cần explicit `--storage gcs`.
ML-sample manifest không thay thế completed Silver manifest.

Chỉ metadata của toàn snapshot và bytes của selected development files được
kiểm tra. Không hash raw CSV upstream, quarantine hoặc final-test partitions.
Manifest ghi rõ selection, selected inputs và `final_test_data_read=false`;
không coi đây là xác minh toàn bộ source snapshot hoặc final data.

Ưu tiên bounded accepted sample khi tích hợp thật. M1 phải bàn giao artifacts
và manifest; các đường dẫn trong báo cáo không có sẵn chỉ nhờ pull Git.

## Chạy stage

Sau khi có accepted local Silver artifact, thay hai đường dẫn input dưới đây
bằng output thực tế của M1. Không dùng dataset đầy đủ nếu task chưa cho phép:

```powershell
$codeSha = git rev-parse HEAD
docker compose run --rm -T dev python -m models.prepare_training_data --input artifacts/run_id=phase2-real/stage=bronze_to_silver/attempt_id=01/silver --input-manifest artifacts/run_id=phase2-real/stage=bronze_to_silver/attempt_id=01/manifest.json --output artifacts/ml --config configs/evaluation_protocol.yaml --run-id ml-development --attempt-id 01 --code-sha $codeSha
```

Output nằm ở `artifacts/ml/run_id=ml-development/stage=ml_preparation/attempt_id=01/`.
Retry dùng attempt mới. Attempt tồn tại không bị ghi đè; failure có thể để lại
thư mục chưa hoàn tất, nhưng không có completed manifest. Input/output không
được chồng lấn. `code_sha` do caller cung cấp; commit source trước handoff tái
lập theo SHA. M02/preparation đang phát triển chưa được Git HEAD đại diện.

Receipt ML có protocol/contract version, protocol review status, code SHA,
input-manifest checksum, selected-file checksums, config/supporting-config
checksums, output schemas/counts/checksums, effective K, runtime và duration.
Mọi input/config được giữ nguyên trong run; thay chúng sẽ làm validator từ chối
reuse. Khi archive/handoff, giữ đúng Git/config/input versions cùng receipt.

Read-back kiểm tra schema, required values, counts và multiset equality với
frames đã chuẩn bị. Manifest được publish cuối cùng. Hàm
`validate_preparation_manifest` kiểm tra riêng ML metadata/counts và bytes;
không dùng validator M1 để chấp nhận stage ML. Nó không tự chạy lại business
transformations khi consumer gọi sau này.

## Kiểm chứng và phạm vi còn lại

```powershell
docker compose run --rm -T dev pytest -q tests/models/test_preparation.py
powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/verify.ps1 -Scope ml
```

Tests tự tạo typed Parquet và manifest upstream synthetic từ fixture M02;
không cần dữ liệu thật của M1. Spark phải khớp expected development: 6 pairs,
3 users, 3 items và 2 evaluation users. Tests kiểm tra shuffle/leakage, invalid
Silver, overflow, không có eligible users, read-back failure, immutable retry,
tampering và không đọc/hash final partitions. Test `.collect()` chỉ dùng trên
fixture nhỏ, không phải cách triển khai production.

[Popularity baseline và evaluator](popularity.md) đã dùng lại các artifacts này
trong pipeline development synthetic. [ALS local](als.md) cũng tiêu thụ cùng input.
[Raw-ID export](serving_export.md) đã có trên fixture; final-test labels thật,
cloud execution, real-data scale benchmark và consumer acceptance vẫn chưa có.
[Local readiness](local_readiness.md) ghi lần tái lập từ clone sạch và benchmark synthetic có giới hạn.

Readiness Silver thật 20k (`docs/ml/silver_readiness.md`, lịch sử trong Git)
đã kiểm tra schema, populations,
mappings và workload trước training. Sample nhận ngày 2026-11-16 có 0 eligible
evaluation users; đây là diagnostics, không phải real-data baseline đã accepted.
Preflight hiện tại và mode generation mới nằm ở
[eval-only generation](eval_only_generation.md).
