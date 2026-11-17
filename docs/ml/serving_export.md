# M2 → M3: raw-ID export và fixture bàn giao

M2 đã có development export từ **một completed ALS comparison**. M3 có thể đọc
fixture/expected và chạy consumer checks ngay, không cần dữ liệu thật của M1.
Owner M2; M3 review schema/fallback và acceptance. Trạng thái vẫn
`pending_consumer_review`; đây chưa phải active serving release hoặc xác nhận
ALS là model tốt nhất. Không ghi Firestore, BigQuery hoặc registry/active.

## Intuition, schema và pipeline

[serving_export.py](../../src/models/serving_export.py) dịch indexed IDs bằng
mappings của đúng preparation parent. Code không fit model, join labels hoặc
lọc lại evaluation users. Export phải giữ **toàn bộ train generation users**,
kể cả người không có eligible evaluation label.

| Table | Grain / schema |
|---|---|
| `top_k_serving` | Một raw user: `user_id BIGINT, model_version string, k_requested int, k_effective int, recommendations array<struct<product_id:bigint,rank:int,score:double>>` |
| `popularity_fallback` | Một version: cùng fields trừ `user_id`, chứa global weighted-popularity list |

Array position là rank, bắt đầu từ 1; ordering giữ `score DESC, raw product_id
ASC`. ALS scores âm vẫn hợp lệ. `k_effective=min(K, train candidate count)`;
input lists ngắn/thiếu user làm export fail, không pad hoặc âm thầm thay ALS
bằng fallback. Global fallback để M3 xử lý serving requests sau này; mọi
generation user phải có cùng popularity list trước khi rút gọn thành một row.

```text
ALS comparison receipt -> verify exact preparation/protocol/mapping identities
ALS predictions + user/item mappings -> ordered raw-ID rows for all train users
popularity predictions -> assert one global list -> raw-ID fallback
both tables -> stamp one version -> consumer checks -> Parquet read-back
recheck producer provenance -> publish development receipt, acceptance pending
```

Reject duplicate/unknown mapping keys trước inner joins để không mất hoặc nhân
dòng. Không cast raw IDs qua float. Fixture dùng IDs lớn hơn `2^53`; đọc bằng
Spark LONG hoặc parser giữ số nguyên chính xác, không qua floating-point IDs.

## Config, version và artifact identity

[serving_export.yaml](../../configs/serving_export.yaml) là đề xuất contract
M2 → M3, tách khỏi config vận hành serving của M3. Primary là ALS và fallback
là weighted popularity từ cùng comparison, không phải model selection bằng
final-test metrics. M3 cần review chính sách fail khi thiếu predictions và
global fallback trước acceptance.

`model_version=dev-<sha256>` được tính từ checksum comparison manifest,
checksum export config và full export code SHA. Comparison receipt đã chứa
model/mapping/input identities. Thay một identity sẽ tạo version khác; retries
của cùng bundle giữ version. Baseline config version hoặc Spark model UID
không được dùng thay cho version của bundle.

[export_serving.py](../../src/models/export_serving.py) ghi `top_k_serving/`,
`popularity_fallback/` và `manifest.json` trong attempt mới. Receipt ghi version,
K, generation/served/candidate/fallback counts, export/protocol versions,
input/config checksums, output schemas/counts/checksums và runtime. Retry không
ghi đè attempt cũ; failure không publish completed manifest. Source chưa commit
chưa được HEAD đại diện: commit trước handoff cần tái lập theo SHA.

## Fixture và cách chạy

[Fixture](../../tests/fixtures/serving_export_fixture.json) và
[expected](../../tests/fixtures/serving_export_expected.json) độc lập có 3
generation users, 3 candidates, K=2, raw IDs lớn, tie và negative scores. Expected
được viết tay theo mappings/ranks, không lấy ALS fit scores làm golden values.
Tests cũng nối toàn bộ synthetic Silver → preparation → ALS comparison → export;
kết quả phải giữ 3 generation users dù evaluation chỉ có 2 users.

```powershell
docker compose run --rm -T dev pytest -q -p no:cacheprovider tests/models/test_serving_export.py
```

Sau khi đã có completed local comparison theo [ALS guide](als.md):

```powershell
$codeSha = git rev-parse HEAD
docker compose run --rm -T dev python -m models.export_serving --input artifacts/ml/run_id=ml-development/stage=als_development/attempt_id=01 --input-manifest artifacts/ml/run_id=ml-development/stage=als_development/attempt_id=01/manifest.json --output artifacts/ml --config configs/serving_export.yaml --run-id ml-development --attempt-id 01 --code-sha $codeSha
```

CLI mặc định local; [GCS I/O](remote_io.md) cần `--storage gcs` và chưa có
live cloud verification. Không có activation hoặc final-test mode.
Spark chỉ đọc predictions và mappings. Producer provenance checks vẫn hash
selected development bytes theo upstream validators; không scan/hash raw CSV
hoặc final partitions. Output URI lấy từ receipt, không đoán theo `current`.

## M3 kiểm tra bundle nhận được

Consumer metadata validator chỉ mở exported output files. Source/config
identities được giữ trong receipt để audit; consumer không cần giữ training
inputs. Producer đã xác minh bytes của provenance riêng trước publication bằng
`verify_export_provenance`. Việc kiểm tra checksum không thay human acceptance.

```python
from common.storage import read_json
from models.export_serving import validate_serving_manifest
from models.serving_export import validate_serving_tables

receipt = read_json("<export-attempt>/manifest.json")
validate_serving_manifest(receipt)
tables = {
    name: spark.read.parquet(output["uri"])
    for name, output in receipt["outputs"].items()
}
counts = validate_serving_tables(
    tables, receipt["model_version"], receipt["k_requested"],
    receipt["counts"]["candidate_items"],
)
assert counts["served_users"] == receipt["counts"]["served_users"]
```

Consumer checks khóa schema/raw IDs, distinct items/users, ranks, score order,
finite scores, effective K, một global fallback và cùng version. M3 tiếp tục
chịu trách nhiệm serving lookup, fallback usage, Firestore read-back và
activation/rollback; chưa có acceptance của các phần đó trong task này.

[Consumer integration local](serving_consumer.md) nối output producer thật vào
`MemoryStore` M3, giữ requested K=10 và effective K theo catalog. Có bounded
read-back/failure checks; human acceptance và Firestore/cloud vẫn còn riêng.

[Runner integration](runner_integration.md) nối Silver và ML thật trên fixture
đến receipt này; adapter giữ cùng raw schema và consumer checks cho M3.
