# M2 → M3 — consumer integration local

Owner adapter: M2; M3 review semantics/config và acceptance. Trạng thái vẫn
**pending consumer review**. Đường này dùng `MemoryStore` trong process, không
phải Firestore Emulator hoặc Firestore thật; không đổi active release.

## Intuition và contract

Consumer nhận completed `serving_export` manifest và hai Parquet outputs thật
của M2. Nó chỉ mở export files và local consumer configs, không cần training
inputs, model factors hoặc upstream configs mà producer đã xác minh.

[serving_ml_local.yaml](../../configs/serving_ml_local.yaml) tham chiếu serving
config M3 và evaluation protocol M2. Loader lấy K từ protocol, giữ các settings
store/namespace/limits của M3. Với fixture hiện tại: **K requested = 10,
candidate count = 3, K effective = 3**. `serving.yaml` và fixture riêng của M3
vẫn dùng requested K=3; integration không sửa chúng hoặc giảm K của M2.
Checksum/byte size của protocol trong export phải khớp consumer config.

## Pipeline và failure behavior

```text
completed serving_export receipt
  -> require local paths, matching protocol/K and bounded declared users
  -> validate output inventory/checksums + schemas/values/counts
  -> collect at most max_served_users + 1 rows (currently 20 + 1)
  -> preserve raw IDs/order/scores; unwrap verified fallback
  -> write MemoryStore version -> read back every user + fallback
  -> CLI-only ephemeral activation -> known/unknown lookup -> audit JSON
```

[load_ml_export.py](../../src/serving/load_ml_export.py) dùng lại validators M2
và `write_version` của M3. Fallback được kiểm tra version/K/order trước khi
chuyển thành list. Raw IDs giữ Python integer/Spark LONG, không đi qua float;
document IDs là `str(raw_user_id)` theo consumer contract.

`load_export` không activate pointer. Nếu ghi/read-back lỗi, version mới mất
completion marker và không được activate; pointer cũ giữ nguyên. Partial data
có thể còn trong store lỗi. Version đã tồn tại bị từ chối, không overwrite hoặc
thu hồi completion marker của version trước đó. Store của CLI chỉ sống trong
một process, không tạo serving state bền vững.

CLI từ chối cloud references và report đã tồn tại. Nó recheck receipt và config
identities trước activation local. Report lưu export/config/code checksums,
version, K và served/read-back counts; `consumer_acceptance=pending`,
`active_release_changed=false`.

## Chạy bằng runtime chung

Từ repo root, chọn output namespace mới. Source chưa commit phải được nhận
diện bằng checksum package/code thực tế; HEAD chỉ đại diện source đã commit.

```powershell
$codeSha = git rev-parse HEAD
docker compose run --rm -T dev python scripts/build_job_package.py --output artifacts/m2-m3-fixture-20261112/bundle
docker compose run --rm -T dev python scripts/run_pipeline.py --input tests/fixtures/pipeline_ml_input_manifest.json --output artifacts/m2-m3-fixture-20261112/runs --config configs/pipeline_ml_local.yaml --run-id m2-m3-fixture --attempt-id 01 --code-sha $codeSha --python-package artifacts/m2-m3-fixture-20261112/bundle/project.zip
$outer = Get-Content -Raw artifacts/m2-m3-fixture-20261112/runs/run_id=m2-m3-fixture/stage=ml/attempt_id=01/manifest.json | ConvertFrom-Json
$exportReceipt = $outer.children.serving.uri
docker compose run --rm -T dev python -m serving.load_ml_export --manifest $exportReceipt --output artifacts/m2-m3-fixture-20261112/readback.json
```

Runner vẫn dùng analytics placeholder. Lượt này chứng minh đường Silver/ML/
consumer local, không chứng minh analytics runner hoặc cloud. Report và mọi
data/package/log tiếp tục nằm trong `artifacts/` được ignore.

## Tests và giới hạn acceptance

```powershell
docker compose run --rm -T dev pytest -q -p no:cacheprovider tests/models/test_serving_consumer.py tests/serving
powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/verify.ps1 -Scope all
```

Tests fit pipeline ML thật từ synthetic Silver rồi consume completed export.
Coverage gồm exact known-user read-back, unknown fallback, generation population,
requested/effective K và không mở training dependencies. Failure cases: K hoặc
protocol mismatch, vượt scope, cloud references, checksum drift, duplicate users,
fallback sai version/thiếu items, partial writes và corrupt read-back. CLI tests
kiểm tra report thực, không overwrite và không start Spark cho cloud references.

M3 cần review integration config, protocol/export semantics và ghi consumer
acknowledgement. Firestore adapter, cloud read-back và activation release vẫn là
các bước riêng. M1 cần bàn giao completed Silver artifacts và development scope
phù hợp ML; sample analytics không tự động đạt complete-user-history hoặc
coverage cho pilot ~1M.

## Kết quả tự chạy ngày 2026-11-12

Base HEAD: `8bc006ba8f022ada250081ec794ce44d6f64f033`. Adapter/config/tests
ở working tree chưa commit khi chạy; SHA này không tự đại diện các file mới.
Source ZIP và các `consumer_code`/`consumer_configs` checksums trong report
nhận diện bytes thực tế. Đã đối chiếu **36 Python modules** trong ZIP với
working tree, tất cả khớp.

- `verify.ps1 -Scope all`: quality, Spark smoke và **294 tests pass**, trong
  480,31 giây; 2 PySpark SQLContext deprecation warnings cũ.
- Có **15 tests consumer integration mới**, gồm cả CLI và failure cases.
- Fresh runner: 20 development events → 6 train interactions, 3 users/candidates,
  2 evaluation users → **3 exported/served users** và 1 global fallback.
- Consumer CLI: **PASS**, read-back cả 3 users và unknown-user fallback cùng
  version; requested K=10, effective K=3. Không phải 20-user acceptance.
- `consumer_acceptance=pending`, `active_release_changed=false`,
  `final_test_data_read=false`; analytics trong runner vẫn là placeholder.

Local evidence: `artifacts/m2-m3-fixture-20261112/readback.json`,
`source_check.json`, `bundle/package_manifest.json` và logs trong cùng root.
Full-suite log: `artifacts/m2-m3-consumer-verification.log`. Chúng được Git ignore.

```text
source ZIP     f12b7170e5c4eb54b432c9c38d4ef30d6b1ddabd360b240eba2a6a83b31fc7ec
export receipt 9091ad0d7064ae5f594ea2122d43ded7a9ef083048fd50fa5fd449797bdfa428
consumer code  f2cdad7aea14a60599f2318cfdd07002a631370a268c208360fba583cbbc0ed7
protocol       411b42bd4ad695f7ac47049eafefae63ceb62b95f9fb7930f7833fae896ec5a0
```

M3 có thể review fixture output và chạy lại consumer ngay, không cần cloud
hoặc training data. Khi chuyển sang dữ liệu thật, cần M1 bàn giao artifact
thật và kiểm tra development eligibility; khi chuyển sang Firestore/release,
cần M3/team hoàn tất implementation, review và acceptance tương ứng.

[Bundle fixture bàn giao M3](m3_handoff.md) ghi archive/checksums, nội dung và
lệnh nhận/kiểm chứng trong thư mục độc lập. Consumer code đã commit; producer
receipt và identities của lần chạy trước được giữ nguyên.
