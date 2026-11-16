# Exact ALS scoring theo block

Owner M2; M1 review runtime/input, M3 review ranking/export semantics. Phạm vi:
implementation và kiểm chứng synthetic local. Không có real-data training,
final-test access, cloud execution hoặc consumer acceptance trong task này.

## Hành vi và giới hạn

[Scorer](../../src/models/scoring.py) giữ full candidate catalog, repeat-purchase
policy và `score DESC, raw product_id ASC`. Mỗi block vẫn gọi chính
`ALSModel.transform`; không thay dot product bằng implementation số học khác,
không dùng approximate retrieval hoặc truncate candidates trước ranking.

User và item IDs được đọc bằng keyset pagination, mỗi lần collect tối đa block
size, kể cả IDs không liên tục. Mỗi score table chỉ chứa một user/item block.
Với các item blocks rời nhau, top-K toàn catalog nằm trong union của các
partial top-K; merge dùng cùng ordering nên giữ cả tie ở biên K.

Config [als.yaml](../../configs/als.yaml) hiện đặt:

```yaml
limits:
  max_train_interactions: 100000
  max_scoring_pairs: 1000000
scoring:
  strategy: blockwise_exact
  user_block_size: 128
  item_block_size: 256
```

Score table tối đa **32.768 pairs**, còn total requested U×I vẫn bị cap
1.000.000 trước scoring. Không tự tăng caps. Mỗi partial/best list giữ tối đa
B_user×K rows; merge nhận tối đa 2×B_user×K rows trước khi chọn lại top-K.
Tổng state kết quả có thể là O(U×K). Input/factors,
Spark task/shuffle overhead và việc scan lại catalog vẫn tốn tài nguyên.
Đây là bound trên score table, không phải giới hạn cứng cho tổng JVM RSS.

## Resource lifecycle và failure

Context `recommend_als_blockwise` materialize partial top-K vào DISK_ONLY RDD,
local-checkpoint để cắt lineage, bỏ state của item block trước sau khi merge
mới hoàn tất. Cuối context unpersist mọi checkpoint; caller phải consume/write
predictions bên trong context. Runner dùng `ExitStack` để cleanup cả khi
evaluation/read-back/publication lỗi.

Checkpoint nằm trên executor-local disk và không phải durable stage artifact.
Executor loss có thể làm attempt fail; retry theo immutable attempt mới.
Scorer từ chối `spark.dynamicAllocation.enabled=true` vì executor có thể bị
thu hồi. Đường cloud/static-cluster cần M1 kiểm chứng live; không coi tests
local hay transport-mocked tests là Dataproc acceptance.

Cold requested users không có prediction row và vẫn giữ zero contribution
trong evaluator. Candidate thiếu factor hoặc known-user score không finite
làm stage fail. Mọi successful development receipt tiếp tục giữ nguyên frozen
evaluation/generation semantics; tách served subset là task tiếp theo.

## Integration và backward compatibility

[run_als.py](../../src/models/run_als.py) chọn blockwise khi config có `scoring`.
Manifest thêm object cùng tên với strategy, block sizes, blocks scored,
max block pairs, retained top-K rows và storage policy. Validator đối chiếu
shape/counts với config, training users, candidate count và effective K.
Thiếu/sửa telemetry không được coi là completed receipt hợp lệ.

Config lịch sử không có `scoring` tiếp tục dùng Cartesian reference và receipt
cũ. Training parameters, evaluation protocol, raw-ID schema, caps và dependency
lock không đổi. Source/config checksum của run mới khác run cũ; không sửa các
receipts, ZIP handoff hay historical config snapshots để làm chúng khớp.

## Kiểm chứng và benchmark

Tests tại [test_block_scoring.py](../../tests/models/test_block_scoring.py)
so với Cartesian reference trên cùng model: block sizes/shuffle/effective K,
cross-block ties/raw IDs, cold-only output, invalid scores, total-work guard,
checkpoint cleanup khi thành công/lỗi, config guards và dynamic allocation.
Tests ALS integration kiểm tra receipt mới và từ chối block telemetry bị sửa.

Focused run: **42 tests pass** trong **111,20 giây**, bao gồm bộ ALS cũ và
block scorer mới. So sánh thứ tự/IDs exact; scores dùng tolerance
`rel=1e-7, abs=1e-8`. Popularity/evaluator không thay đổi.

Full `verify.ps1 -Scope all`: quality và Spark smoke **PASS**, **323 tests pass**
trong **488,70 giây**, có 2 PySpark SQLContext deprecation warnings cũ. Suite
bao gồm ML runner, raw-ID export, consumer và GCS transport-mocked regression;
không gồm live GCS/Dataproc/Firestore hoặc real-data acceptance.

Benchmark CLI chỉ tạo synthetic interactions, fit cùng một model cho hai
methods và kiểm tra exact output digest:

```powershell
docker compose run --rm -T dev python scripts/benchmark_als_scoring.py --output artifacts/scoring-benchmark-new-attempt
```

Mỗi output directory mới là immutable. CLI ghi code/config identities, method
order, workload, duration, Python/JVM/process-tree RSS và Spark event-log task
metrics (spill, peak execution memory). Checkpoint DISK_ONLY I/O không đồng
nghĩa shuffle spill. RSS process tree có thể đếm lặp shared pages; mỗi case
chỉ có một observation/method trong cùng JVM, theo thứ tự reference rồi
blockwise. Không dùng các observations này để khẳng định speedup hoặc giảm
RAM tổng thể; cần resource pilot được thiết kế riêng khi M1 có input hợp lệ.

### Quan sát ngày 16/11/2026

Cả hai methods cho **cùng exact digest của IDs/order/scores** ở cả hai cases.
Default block sizes là 128×256; K=10, ALS parameters giữ nguyên. Duration gồm
scoring guards, materialization, ordered output hashing và checkpoint cleanup;
không gồm fit hoặc input/factor caching trước measurement.

| Users × items | Method | Pairs / score table lớn nhất | Blocks | Duration (giây) |
|---|---|---|---:|---:|
| 32 × 64 | Cartesian reference | 2.048 / 2.048 | 1 | 2,75 |
| 32 × 64 | Blockwise exact | 2.048 / 2.048 | 1 | 3,64 |
| 512 × 512 | Cartesian reference | 262.144 / 262.144 | 1 | 2,63 |
| 512 × 512 | Blockwise exact | 262.144 / **32.768** | 8 | 8,31 |

Memory/disk spill là **0 bytes** ở cả bốn observations. Peak task execution
memory ở case lớn: reference **14.688.240 bytes**, blockwise **16.908.256 bytes**.
Peak JVM RSS tương ứng **970.330.112 / 1.137.909.760 bytes**; peak Python-driver
RSS **97.013.760 / 97.206.272 bytes**. Full samples/baselines có trong JSON.
Các số này lấy từ `benchmark-02/benchmark.json`, với source/config được kiểm
tra trước và sau execution. Task metrics chỉ lấy tasks chạy trong cửa sổ đo,
loại các tasks ancestor đã chạy trước measurement. Lượt `benchmark/` giữ lại
như observation cũ; dùng `benchmark-02/` để tái kiểm tra số liệu cuối cùng.

Ở workload nhỏ này, chia block có thêm jobs, checkpoint/Python serialization
và chậm hơn; RSS/task peaks quan sát được cũng không thấp hơn. Kết quả chứng
minh bound score table và equivalence, **chưa chứng minh giảm tổng RAM hoặc
pilot 1M chạy được**. Không tăng cap từ kết quả này; scope/export vẫn cần làm.

Evidence task nằm local, ignored tại
`artifacts/ml-block-scoring-20261116/attempt-01/`, gồm baseline hashes,
focused tests, benchmark, full verification logs và source/config package
`source-package/project.zip`. Các số counts/metrics cũ
trong readiness/report trước task là historical evidence; không đại diện
identity source/config scorer mới.
