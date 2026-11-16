# ALS implicit baseline local và so sánh với popularity

M2 có pipeline development `preparation → fit/save/load ALS → predictions →
shared evaluator`. Cùng run tính lại popularity từ chính preparation input để
giữ cùng protocol/candidates/labels/users. Đây là local implementation được
kiểm tra trên synthetic fixture; chưa phải acceptance trên dữ liệu thật.
Owner M2; M1 review input, M3 review semantics/export. Config vẫn chờ review.

## Đọc intuition trước implementation

[als.py](../../src/models/als.py) nhận positive weighted interactions đã lọc
train time. Với implicit feedback, preference thể hiện độ tin cậy của activity,
không phải rating sao hoặc xác suất purchase. ALS học vector cho từng user/item;
dot product là score để xếp hạng. Không truyền labels/holdout vào hàm fit.

[Config](../../configs/als.yaml) đề xuất một baseline cố định: rank 8, 10
iterations, regularization 0.1, alpha 40, seed 42, 2 user blocks và 2 item blocks.
`implicitPrefs=true`, `nonnegative=false`, `coldStartStrategy=nan`. Đây là lựa
chọn khởi đầu tường minh, chưa được chọn bằng metrics thật hoặc tuning search.
Seed/partition order hỗ trợ tái lập, không bảo đảm bitwise refits giữa các máy.

API được đối chiếu trực tiếp với PySpark **3.5.3** trong image của project;
[Spark ALS 3.5.x documentation](https://spark.apache.org/docs/3.5.7/ml-collaborative-filtering.html)
giải thích implicit feedback và cold start. Không đổi dependency/runtime.

## Schema và ranking

Train schema giữ `user_idx int, item_idx int, preference double`; mappings vẫn
giữ raw IDs BIGINT. Code reject duplicate pairs, invalid IDs, preferences
overflow/underflow khi cast float và catalog không khớp train. Spark ALS dùng
float ratings; việc double còn finite chưa đủ để fit an toàn.

Factors phải có đủ train IDs, đúng rank và finite values. Khi load model đã
lưu, code kiểm tra UID/rank, factor keys và exact factor multiset equality.
Tests chỉ yêu cầu persistence giữ giá trị, không khóa exact scores của refits.

Predictions dùng shared schema `user_idx int, recommendations
array<struct<item_idx:int,score:double>>`. Scorer chấm điểm **toàn bộ** frozen
candidate catalog rồi chọn `score DESC, raw product_id ASC`. Điều này xử lý
được ties ngay tại K boundary; sắp lại một list đã truncate không đủ. Seen
items vẫn được giữ theo repeat-purchase protocol.

Config hiện chọn [blockwise exact scorer](block_scoring.md): mỗi score table
tối đa 128 users × 256 items = 32.768 pairs. Spark tính scores như exact
Cartesian reference; partial top-K được gộp với cùng ordering. Reference vẫn
giữ trong `als.recommend_als` để kiểm chứng trên fixture nhỏ. Context quản lý
disk checkpoint của top-K; dynamic allocation phải tắt cho execution mode này.

Hai giới hạn tổng workload vẫn được kiểm tra trước workload tương ứng:

- Tối đa **100.000 train interactions**; CLI kiểm tra preparation metadata trước
  khi đi xác minh byte identities upstream.
- Tối đa **1.000.000 requested users × candidates** trước khi tạo scoring pairs.
  Chia block kiểm soát kích thước trung gian; không giảm tổng chi phí U×I hoặc
  chứng minh sẵn sàng cho pilot/full-data. Chưa tăng caps.

Candidate thiếu factor làm stage fail, không silently thu hẹp catalog. Cold
requested users được đếm riêng và không có prediction row; evaluator vẫn giữ
zero contribution của họ. Known-user scores không finite làm stage fail.
CLI dùng cùng train users vừa fit nên receipt thành công yêu cầu cold/missing
generation bằng zero; cold entities của holdout vẫn nằm ở preparation receipt.

## Artifacts, CLI và provenance

[run_als.py](../../src/models/run_als.py) chỉ nhận completed `ml_preparation`
artifact local mặc định; [GCS I/O](remote_io.md) cần `--storage gcs`, chưa có
live cloud verification hoặc final-test mode. Dùng accepted bounded input,
không dùng full dataset chỉ vì CLI có thể nhận một đường dẫn.

```text
model/                         Spark metadata + user/item factors
als_predictions/               one row per generated train user
popularity_predictions/        same generation population
als_per_user_metrics/          frozen evaluation users
popularity_per_user_metrics/   identical evaluation users
metrics.json                   {als: report, popularity: report}
manifest.json                  published after read-back and byte verification
```

Sau khi có preparation output hợp lệ theo [hướng dẫn](preparation.md):

```powershell
$codeSha = git rev-parse HEAD
docker compose run --rm -T dev python -m models.run_als --input artifacts/ml/run_id=ml-development/stage=ml_preparation/attempt_id=01 --input-manifest artifacts/ml/run_id=ml-development/stage=ml_preparation/attempt_id=01/manifest.json --output artifacts/ml --config configs/als.yaml --run-id ml-development --attempt-id 01 --code-sha $codeSha
```

Output stage là `als_development`. Mỗi retry dùng attempt mới. Model được
save/load trước predictions; cả bốn bảng và metrics JSON phải read-back thành
công. Receipt ghi parameters, code/config/protocol/popularity/input identities,
workload counts và checksums. Model checksums bao gồm JSON metadata và factors;
hidden CRC files là bookkeeping, không nằm trong model identity. Khi failure,
attempt có thể còn partial artifacts nhưng không publish completed manifest.

Config có `scoring` yêu cầu receipt ghi strategy, block sizes, số blocks,
max block pairs và retained top-K rows; validator đối chiếu với workload.
Historical configs không có `scoring` giữ Cartesian path/receipt cũ.

`validate_als_manifest` kiểm tra metadata/counts/bytes, không tự fit/evaluate lại.
Nó theo preparation provenance và chỉ recheck selected development data; không
hash raw CSV/final partitions. Giữ các parent artifacts/configs khi handoff.
Source chưa commit chưa được HEAD đại diện; commit trước handoff cần tái lập.

## Kiểm chứng và giới hạn

```powershell
docker compose run --rm -T dev pytest -q -p no:cacheprovider tests/models/test_als.py tests/models/test_block_scoring.py
powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/verify.ps1 -Scope ml
```

Tests dùng M02 fixture: 6 train pairs, 3 users, 3 items, 2 evaluation users.
Kiểm tra dot-product semantics, save/load, tie tại K, cold users, numerical
guards, workload caps và failure/tamper/retry. Popularity vẫn khớp expected
tính tay; ALS metrics không dùng làm golden scores hoặc chứng minh model tốt hơn.

[Raw-ID serving export/fixture](serving_export.md) đã có cho M3 review. Tiếp theo
là tích hợp bounded Silver thật và benchmark dữ liệu thật khi M1 bàn giao đúng scope.
[Local readiness](local_readiness.md) ghi clean-clone refits và bounded synthetic benchmark. Chưa thực hiện
cloud/full-source, final-test execution, tuning hoặc consumer acceptance.
