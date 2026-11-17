# Popularity baseline và evaluator development

M2 đã có pipeline local `preparation → popularity → evaluation`. Kiểm chứng
hiện dùng synthetic fixture; chưa có real-data acceptance hoặc final-test
execution. [ALS](als.md) và [raw-ID export](serving_export.md) đã dùng lại pipeline.
M1 review input compatibility; M3 review score/metric
semantics. [Config baseline](../../configs/popularity.yaml) và
[protocol](../../configs/evaluation_protocol.yaml) vẫn `pending_consumer_review`.

## Intuition và schema

[Popularity](../../src/models/popularity.py) đề xuất score bằng **tổng train
preference theo item**. Nó dùng lại weights của preparation, không phải chỉ
đếm purchases. Labels và holdout không được truyền vào hàm fit. Mọi known train
user nhận cùng danh sách; không loại seen items vì protocol giữ repeat purchases.

Tie được phá bằng raw `product_id`, không phụ thuộc thứ tự partition hoặc indexed
ID. Stage chỉ gom top-K thành một array rồi broadcast một row đó tới users;
không tạo toàn bộ tích users × catalog. Fixture chưa chứng minh scale; cần đo
shuffle/cache/output cost ở pilot.

| Artifact | Grain / schema |
|---|---|
| `item_scores` | Một candidate: `item_idx int, product_id BIGINT, score double` |
| `predictions` | Một train user: `user_idx int, recommendations array<struct<item_idx:int,score:double>>` |
| `per_user_metrics` | Một evaluation user: `user_idx`, list/label counts, hits, AP@K, Recall@K |
| `metrics.json` | K requested/effective, candidate/generated/evaluation/missing counts, MAP/Recall/coverage |

Array position xác định rank. Predictions vẫn dùng indexed IDs nội bộ; đây chưa
phải schema `top_k_serving` với raw user/product IDs cho M3.

## Evaluator dùng chung

[ranking.py](../../src/models/ranking.py) nhận predictions, labels, evaluation
users và candidate mapping; có thể dùng lại cho ALS sau này. Chỉ scalar summaries
được lấy về driver. Hàm Python trong `aggregate` xây Spark SQL expression,
không phải Python UDF chạy từng row.

- Bắt đầu từ frozen evaluation users, left-join predictions. Row thiếu hoặc
  array rỗng đóng góp zero và được đếm là missing; null array/entry là lỗi schema
  dữ liệu, không tự sửa thành prediction hợp lệ.
- Labels phải khớp chính xác population và chứa distinct candidate items.
  Predictions ngoài population được validate nhưng không ảnh hưởng mean/coverage.
- Reject duplicate users/items, unknown candidates, NaN/Infinity, quá effective K
  hoặc sai `score DESC, product_id ASC`. Lists ngắn hơn K được phép và bị đánh
  giá trên cùng mẫu số, phù hợp với model có thiếu recommendations.
- AP@K chia tổng precision tại relevant ranks cho `min(K, số labels)`;
  Recall@K chia hits cho toàn bộ labels. Catalog coverage chia số distinct items
  được recommend cho evaluation users cho toàn bộ train candidate count.

Fixture M02 cho scores `9, 9, 4`; thứ tự là items `0, 1, 2`. Hai evaluation
labels nằm ở ranks 1 và 3 nên MAP@10 = `(1 + 1/3)/2 = 2/3`, Recall@10 = 1,
coverage = 1. Đây là số học trên synthetic data, không phải chất lượng thật.
[Expected JSON](../../tests/fixtures/popularity_expected.json) được tính tay;
không thay expected M02 để khớp implementation mới.

## CLI và receipt

[CLI](../../src/models/run_popularity.py) nhận **completed `ml_preparation`
artifact**, không nhận trực tiếp Silver hoặc sample CSV. Code kiểm tra receipt
và checksums upstream, yêu cầu cùng exact protocol config, fit/evaluate, ghi
attempt mới, read-back đủ ba bảng và metrics JSON rồi publish manifest cuối.
Validator preparation recheck selected development bytes; không mở/hash final
partitions hoặc raw CSV. Cần giữ các parent artifacts/configs cho lần xác minh.

Sau khi đã có preparation output hợp lệ theo [hướng dẫn](preparation.md):

```powershell
$codeSha = git rev-parse HEAD
docker compose run --rm -T dev python -m models.run_popularity --input artifacts/ml/run_id=ml-development/stage=ml_preparation/attempt_id=01 --input-manifest artifacts/ml/run_id=ml-development/stage=ml_preparation/attempt_id=01/manifest.json --output artifacts/ml --config configs/popularity.yaml --run-id ml-development --attempt-id 01 --code-sha $codeSha
```

Receipt `popularity_development` ghi code SHA, config/protocol/input-manifest
checksums, review status, counts, runtime, duration và output checksums. Cold
diagnostics nằm trong preparation manifest được liên kết, không bị thay bằng
generated/evaluation counts. Retry dùng attempt mới. Failure không publish
completed manifest; không ghi đè attempt cũ. Source chưa commit chưa được Git
HEAD đại diện: commit trước handoff cần tái lập theo SHA.

`validate_popularity_manifest` kiểm tra metadata, byte identities và inventory;
nó không tự tính lại Spark metrics khi consumer gọi sau này. Content equality
được kiểm tra ở read-back trước publication.

## Kiểm chứng và bước sau

```powershell
docker compose run --rm -T dev pytest -q -p no:cacheprovider tests/models/test_popularity_ranking.py
powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/verify.ps1 -Scope ml
```

Tests chạy từ typed synthetic Silver qua preparation, baseline và disk
round-trips; kiểm tra arithmetic, raw-ID ties, thiếu predictions, coverage scope,
invalid lists/labels/preferences, score overflow, retry và read-back failure.
Không cần input thật từ M1 để phát triển các module này.

[ALS implicit local](als.md) đã dùng cấu hình baseline cố định và cùng evaluator.
Tích hợp thật cần bounded Silver artifact/manifest có train/holdout và eligible
labels, cùng review M1/M3. Cloud/full-source/final test vẫn là phạm vi riêng.
