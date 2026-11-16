# M3 → M1 — input kỹ thuật cho Phase 4 sample local

Ngày: **16/11/2026**. Mục tiêu: M1 cấu hình runner gọi analytics và serving thật
trên sample local. Chỉ yêu cầu technical interfaces/config/artifacts; không yêu
cầu project cloud, IAM/Billing, credentials hoặc release activation.

## A. Code/runtime và commands cần bàn giao

| Input | Nội dung cần có |
|---|---|
| Exact versions | Branch + full commit SHA hoặc package/checksum của analytics, serving và validators thực dùng |
| Analytics command | Command prefix + dependencies + supporting files, tương thích runner; config `analytics.yaml` đúng version/checksum |
| Analytics validator | Command nhận `--manifest <completed-stage-manifest>` và kiểm tra metadata/checksums cùng schema/grain/counts/output read-back cần thiết |
| Serving command | CLI/wrapper `stage=serving` đọc exact accepted ML manifest, resolve top-K/fallback rồi load/read-back local |
| Serving backend local | Backend/emulator thực dùng, version, lệnh start/stop, endpoint/port, client/dependencies, cấu hình persistence/lifecycle và cách truyền endpoint vào stage |
| Serving validator | Command nhận completed serving manifest, recheck outputs/counts/read-back/version/fallback mà không retrain ML |

Nhánh `m3/p3-analytics-runner` tại `8c46f14` đã có `scripts/run_analytics.py`.
Đầu vào hiện dùng `--manifest`; runner M1 đang truyền giao diện ở mục B. M1 cần
command/wrapper tương thích cùng validator độc lập và receipt đủ fields, không
cần M3 tạo lại logic RFM/funnel đã có. Serving hiện có MemoryStore unit tests;
cần interface/backend cụ thể cho lần chạy tích hợp và đọc output ML thật.

## B. Giao diện và manifests để M1 nối runner

Các stage nhận `--input --input-manifest --output --config --run-id --attempt-id
--code-sha`, optional `--python-package`; validator nhận `--manifest <uri>`.

| Stage | `--input` | `--input-manifest` |
|---|---|---|
| `analytics` | Accepted Silver directory | Exact completed `bronze_to_silver` manifest |
| `serving` | Accepted ML output root | Exact completed outer `ml` manifest của runner |

M3 cần chỉ rõ cách resolve serving-export child receipt/output aliases từ outer
ML manifest. Nếu chọn giao diện khác, bàn giao wrapper/mapping tường minh để M1
không phải đoán filenames hoặc dùng `current` pointer làm input.

Completed receipt dùng
`run_id=<id>/stage=<analytics|serving>/attempt_id=<id>/manifest.json`, gồm:

```text
status=completed, stage, run_id, attempt_id, code_sha, contract_version
input_manifests [{uri, sha256, bytes}], input_sources
config {uri, sha256, bytes}, python_package (reference hoặc null)
output_uri, output_checksums [{uri, sha256, bytes}]
counts, duration_seconds
```

Files khai báo trong `stage.files` của config runner phải được ghi provenance
trong receipt. Output kiểm chứng và checksums nằm trong namespace attempt.
Config phải chỉ rõ những files stage thực sự cần để chạy/validate từ repo root.

Attempt downstream phải độc lập upstream: ví dụ analytics `02` vẫn đọc Silver
`01`; serving `02` vẫn đọc accepted ML `01`. Attempt tồn tại không được overwrite;
failure exit non-zero và không publish completed receipt. Validator dùng cho
reuse phải kiểm tra artifact hiện có, không chạy lại transformation/load.

## C. Analytics config và output contract

Input kỹ thuật cần chốt:

- Study window UTC, `reference_date`, thresholds, category-missing semantics,
  event-ratio/zero-denominator policy và contract version thực dùng.
- Output paths/schema: `user_rfm` một row/purchasing user; `daily_funnel` grain
  `event_date, category_code`. Counts và cách đối soát từng output.
- Frequency dùng derived `user_session` của Silver, không dùng raw
  `source_user_session`; monetary là purchase-event value theo contract.
- Format local nhận được: Parquet/JSONL và validator tương ứng. Nếu chỉ JSONL
  local thì receipt ghi đúng local mode, không ghi là đã load BigQuery.
- Sample output/expected result và command đọc/validate để M1 đối chiếu wiring.

Schema/count/checksum validation của Silver đã có phía M1 không thay thế
analytics output validation; M3 cần cung cấp validator trên đúng input
snapshot/config đã nhận.

## D. Serving contract và read-back inputs

M1 cần các config/schema đã khớp export M2:

- `k_requested`, quy tắc `k_effective`, ordered ranks `1..k_effective`, distinct
  raw product IDs, score type/finite rule, model-version format và contract version.
- Exact top-K/popularity source references; mapping field names nếu cần; fallback
  phải cùng model version với personalized recommendations.
- Declared served-user selection/count, `max_served_users`, batch size; loader
  không lấy toàn bộ train users thay served subset. M2 hiện K=10, M3 K=3 và
  cap 20; cần values/versions nhất quán để M1 cấu hình, không tự truncate top-K.
- Dev/emulator namespace, collection/document-ID/pointer/fallback names;
  persistence và lifecycle đủ để thực hiện lệnh load/read riêng theo thiết kế.
- Input test-user artifact: known IDs thuộc accepted served subset và unknown ID
  không có trong đó; read-back count theo scope đã chốt (plan hiện có mốc 20 known reads).
- Validator/read-back output cho schema/counts/ranks/same-version fallback,
  partial-load không làm đổi active pointer và khả năng đọc version cũ/rollback.
- Serving receipt ghi accepted ML/export input identity, written/read-back counts,
  model version và output/checksum evidence files; local side effects được kiểm
  tra thêm qua client/owner validator, không chỉ qua checksum file metadata.

M3 có thể dùng recommendation/popularity fixtures để bàn giao interface trước;
real ML export chỉ được sinh sau khi M2 chạy readiness/baseline trên cohort mới.
Những artifacts đó không là điều kiện để bắt đầu chuẩn bị loader/validator.

M1 dùng các input trên để cấu hình stage, retry serving với attempt mới và giữ
ML hợp lệ. Không cần M3 gửi model để retrain khi load fail, và không yêu cầu
cloud/BigQuery/Firestore production để mở khóa lần chạy local này.
