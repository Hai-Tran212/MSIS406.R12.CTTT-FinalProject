# Phase 1 — contract và fixture

Ngày kiểm tra: **2026-11-03 (Asia/Saigon)**. Hoàn thành phần local của
Phase 1: contract tối thiểu, expected Silver/quarantine/counts và validator
có lệnh chạy. Không cần dataset thật hoặc quyền cloud cho phần này.

| Yêu cầu | Kết quả |
|---|---|
| Schema/rules/session | [data_contract.yaml](../../../configs/data_contract.yaml), version `1.0.0`; study window tham chiếu shared config |
| Direct fixture | Giữ 20 records Phase 0 và thêm 20 synthetic records trong [fixture bổ sung](../../../tests/fixtures/bronze_contract_cases.csv) |
| Expected result | [bronze_expected.json](../../../tests/fixtures/bronze_expected.json): đầy đủ values/schema của Silver và quarantine |
| Validator nội dung | [validate_fixture.py](../../../scripts/validate_fixture.py), dùng lại `check_row`/`sha256_file` có sẵn, đọc tối đa 200 synthetic records |
| Manifest | [common/manifest.py](../../../src/common/manifest.py), kiểm tra metadata/đối soát và checksum/size local |
| Interface | Có đủ `--input --output --config --run-id --attempt-id`; nhận full Git SHA qua `--code-sha` |

Đối soát của lần chạy `phase1-contract-20261103`, attempt `02`:

```text
40 raw = 18 Silver + 2 valid duplicates removed + 20 quarantine
```

Hai duplicate hợp lệ gồm một duplicate trong fixture gốc và một duplicate
qua hai files. Invalid duplicate vẫn thuộc quarantine. Phân bố primary
reasons: malformed CSV 2; timestamp sai 4; ngoài study window 1; event type
sai 2; product ID sai 3; category ID sai 1; user ID sai 2; price sai 5.

User 1001 có gaps 29/30/31 phút: ba events đầu cùng session, event thứ tư
mở session mới. User 1002 có timestamp ties và mixed source sessions trong
5 phút, tất cả dùng một derived session. User 1003 có năm fingerprints khác
nhau cho null/literal marker/field boundaries. User 1004 qua UTC midnight
vẫn cùng session nhưng có hai `event_date`. User 1005 giữ source session
quá dài/tab/blank và flag false, không quarantine.

Các lệnh đã chạy từ gốc repo:

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/ingestion tests/contracts
.\.venv\Scripts\python.exe -m black --check src scripts tests
.\.venv\Scripts\python.exe -m flake8 src scripts tests
powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/check_repository.ps1
```

**61 tests passed** (43 ingestion + 18 contract cases); Black, Flake8 và
repository check (required files/local links/manifest JSON syntax) đạt.
Lệnh fixture và `python -m common.manifest --manifest ...` theo
[runbook](runbook.md#phase-1--contract-và-fixture) đều exit 0. Tests có các
ca output sai/session sai/fingerprint sai, checksum bị sửa, attempt trùng,
expected sai, malformed quote/header và manifest chưa completed: đều bị
từ chối. Shuffled input giữ Silver/counts; output row order không bị ràng buộc.

Artifacts thực tế nằm dưới
`artifacts/phase1/run_id=phase1-contract-20261103/stage=fixture_contract/attempt_id=02/`:
`fixture_result.json` và `manifest.json`. Đây là output local được Git ignore.
[Evidence tóm tắt](../evidence/phase1-validation.json) giữ counts/checksums và
phạm vi kiểm tra; có thể tái tạo artifacts bằng runbook với attempt mới.

Python host là 3.11.13 trong `.venv`. Docker daemon chưa chạy ở lần kiểm tra
này, nên chưa chạy lại Phase 1 trong container. Không đổi runtime/dependency.
Git HEAD ghi trong manifest là revision gốc; code Phase 1 còn ở working tree,
nên chưa tuyên bố tái lập được các thay đổi mới chỉ bằng SHA đó.

Contract vẫn **pending_consumer_review**; chưa có review M2/M3 và chưa đóng
M02 cấp team. Spark CSV diagnostics, Parquet schemas/read-back, Silver sample
thật và cloud smoke/cleanup thuộc Phase 2, chưa được xác nhận bởi lần chạy
fixture Python này. Không thiếu input nào để hoàn thành Phase 1 local.
