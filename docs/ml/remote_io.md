# M2 development I/O: local và GCS/Dataproc

M2 có đường I/O GCS cho preparation, popularity, ALS comparison, raw-ID export
và outer ML adapter. **Trạng thái: đã có code và kiểm thử transport mô phỏng;
chưa xác nhận chạy trên GCS/Dataproc thật.** Không mở final-test mode hoặc tăng
workload limits trong thay đổi này. M1 review shared config/runner/package;
M3 vẫn review export semantics trước consumer acceptance.

## Intuition, schema và pipeline

Thuật toán nhận cùng Silver schema và tạo cùng predictions/metrics/raw-ID arrays.
Chỉ thay nơi lưu dữ liệu: Spark đọc/ghi Parquet và model, Python đọc config,
kiểm tra inventory/checksums và publish receipt cuối cùng.

[common/config.py](../../src/common/config.py) resolve graph YAML trong checkout,
flat files do `--files` phân phối hoặc bundle GCS.
[models/artifacts.py](../../src/models/artifacts.py) giữ các phép path cần dùng
cho local/GCS, sử dụng object I/O hiện có trong `common.storage`.

```text
explicit storage mode
  -> resolve/check config identities
  -> verify M1 Silver manifest
  -> list/hash only development partitions
  -> preparation -> ALS/popularity -> shared evaluator -> raw-ID export
  -> verify all child receipts/model/data bytes -> publish outer stage=ml
```

Mặc định CLI là `--storage local`. Mọi root input/input-manifest/output/config
và optional package phải cùng storage mode. GCS cần `--storage gcs` rõ ràng;
local config không được chuyển ngầm sang remote dependency. URI mơ hồ như
traversal, query, encoded separators hoặc glob bị từ chối.
Validator outer dùng cùng flag; validator không khởi động Spark hoặc train lại.

GCS không có directory như filesystem. Mỗi attempt được reserve bằng
`_ATTEMPT.json` create-only với generation precondition, rồi các stage con
ghi trong namespace riêng. Attempt lỗi có thể còn partial objects, nhưng không
có outer completed receipt. Retry phải dùng attempt mới. Không overwrite.

Final isolation giữ trước `spark.read`: chỉ list prefix
`event_date=YYYY-MM-DD` thuộc development bounds, đối chiếu inventory rồi hash
selected Parquet bytes. Không mở/hash final objects hoặc raw CSV của upstream.
Metadata Silver upstream vẫn được đọc để đối chiếu provenance.

## Config bundle và source package

Chạy từ repo root để tạo package local mới; output phải chưa tồn tại:

```powershell
docker compose run --rm -T dev python scripts/build_job_package.py --output artifacts/ml-gcs-package/attempt-01
```

Helper hiện đóng source ZIP, dependency lock, smoke/Silver/ML drivers và các
YAML cần thiết. Nó không upload, không cài dependencies trên cluster và không
tạo cloud resource. Manifest package ghi checksum/bytes của từng file.

Đặt các ML YAML dưới **cùng một immutable GCS prefix**, ví dụ:

```text
gs://<bucket>/<bundle>/configs/ml_pipeline.yaml
gs://<bucket>/<bundle>/configs/evaluation_protocol.yaml
gs://<bucket>/<bundle>/configs/als.yaml
gs://<bucket>/<bundle>/configs/popularity.yaml
gs://<bucket>/<bundle>/configs/serving_export.yaml
gs://<bucket>/<bundle>/configs/data_contract.yaml
gs://<bucket>/<bundle>/configs/project.yaml
```

Giữ bytes YAML đã review; các references như `configs/als.yaml` sẽ resolve
trong prefix config của bundle. Explicit GCS dependencies được giữ nguyên URI.
Các file root/links được ghi checksum trong receipts và kiểm tra lại trước
publication/reuse. Không đặt bundle ở prefix mutable `current`.

Runner Dataproc của M1 phân phối ZIP qua `--py-files`, configs qua `--files`.
Với ML, runner bổ sung `--storage gcs --config-uri <original-config-uri>`.
M2 so bytes của localized root `--config` với URI gốc **trước khi start Spark**,
rồi dùng durable GCS identities để resolve config graph. Các dependency configs
được đọc từ URI bundle; Python/storage dependencies cần tồn tại trên driver
và executors. M1 phải dùng ML driver mới, không dùng marker fixture driver.

Ở pipeline config cloud, config/files/job/package phải trỏ đúng URI bundle.
Owner validator ML ở coordinator cần prefix:

```text
[python, -m, models.run_ml, --storage, gcs]
```

Validator nhận `--manifest` như trước. `configs/pipeline_ml_local.yaml` giữ
nguyên local fixture và analytics placeholder, không phải config cloud runnable.

## Kiểm chứng có thể tự chạy local

```powershell
docker compose run --rm -T dev pytest -q -p no:cacheprovider tests/models/test_remote_io.py tests/infrastructure
powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/verify.ps1 -Scope all
```

Tests dùng fake GCS objects trên temporary files và chặn real ADC. Spark thực sự
prepare/fit/save/load/evaluate/export/read-back, nhưng transport của Spark/model
được ánh xạ về local files. Vì vậy tests chứng minh logic URI/config/manifest,
không chứng minh GCS connector, networking, IAM hoặc multi-node execution.

Coverage gồm graph ngoài checkout/source ZIP; namespace/bucket boundaries;
create-only attempts; config drift; default local không truy cập remote; final
partition isolation; remote receipt validation không start Spark; incomplete
attempt không publish outer receipt; output inventory bị thay đổi bị từ chối.
Các tests runner tiếp tục kiểm tra success/failure/retry/cleanup bằng mock.

### Kết quả local ngày 2026-11-11

`verify.ps1 -Scope all`: **259 tests passed**, 2 cảnh báo deprecation PySpark
hiện có, trong 589,36 giây; quality và Spark smoke đều pass. Bộ host harness
đạt **25 assertions**. Bundle cuối ở `artifacts/ml-gcs-package/attempt-02/`;
13 file identities và source ZIP đã đối chiếu với source hiện tại.
Source chưa commit; baseline HEAD không đại diện thay đổi này, checksum ZIP
xác định chính xác source đã đóng gói. Live cloud smoke chưa chạy; theo xác
nhận của M2, hiện dừng ở code/tests local vì upstream/cloud chưa sẵn sàng.

Sau commit `9edbd81`, [local readiness](local_readiness.md) ghi lần build/checks
từ clone sạch, hai lần fit độc lập cùng Silver receipt và benchmark synthetic
có giới hạn. Các kết quả này chưa thay thế live cloud smoke bên dưới.

## Điểm cần người hoặc upstream để đi tiếp

1. **M1 + team:** accepted project/region/bucket, budget/IAM, dependency và GCS
   connector route; cấu hình cluster/TTL và cleanup runbook. Repo còn resource
   placeholders; không tự suy ra resource hoặc tạo cluster từ đó.
2. **M1 → M2:** exact completed real Silver manifest và artifact có thể đọc được,
   schema/reconciliation/scope, quyền đọc development prefix và ghi ML prefix.
3. **M1 + M2:** đóng/upload immutable bundle, chạy tiny bounded job trên cluster
   thật, đối chiếu package/config/model/read-back, rồi xác minh cluster absent.
4. **M3:** review raw export và consumer semantics; analytics/Firestore thật
   vẫn là nhiệm vụ riêng. M2 không cần chờ Gold để xử lý Silver hợp lệ.

Chỉ sau live smoke mới xác nhận đường cloud đã integrated. ~1M/full-data,
scoring/mapping scale strategy và authorized final-test execution là các bước
khác; không chỉ tăng limits hoặc đổi `SPARK_MASTER` để coi chúng đã hoàn thành.
