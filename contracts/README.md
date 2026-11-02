# Hợp đồng chung giữa các module

Trích quy tắc từ general plan mục 9 và cooperation plan mục 5/8. Các quy tắc dưới đây là baseline theo plan. **Schema đầy đủ, fixture, expected result và validator vẫn cần owner triển khai và producer/consumer review để freeze contract v1.**

## 1. CLI và config

Mỗi executable stage cung cấp giao diện tương đương:

```text
<stage-command> --input <uri> --output <uri> --config <file-or-uri> --run-id <id> --attempt-id <id>
```

Đây là giao diện cần triển khai, chưa phải command có thể chạy trong bộ khung. Stage logic nhận/trả DataFrame hoặc plain data; wrapper I/O mới đọc/ghi cloud. Dùng [quy tắc config](../configs/README.md) thống nhất. Không dùng đường dẫn máy người submit làm đường dẫn trên Dataproc driver; M1 phân phối package/config có version và checksum.

## 2. Quy tắc dữ liệu phải thống nhất

- Thời gian xử lý là **UTC**; scope dữ liệu là **October–November 2019** theo plan. Cutoff ML, RFM reference date và thresholds phải freeze trong config riêng được review.
- Raw CSV có đúng chín trường: `event_time`, `event_type`, `product_id`, `category_id`, `category_code`, `brand`, `price`, `user_id`, `user_session`. M1 chốt encoding/parser/quote/escape/header/multiline và quarantine malformed logical records; không tách CSV bằng dấu phẩy đơn thuần.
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

[Manifest template](stage_manifest.template.json) là mẫu cấu trúc **chưa hoàn tất**; `status=template` và các giá trị `null` không phải output được phép tiêu thụ. Producer/consumer chốt schema/type cụ thể rồi triển khai validator trước tích hợp.

Manifest thành công cần `status=completed`, stage, run/attempt IDs, code SHA, contract version, input manifest/checksum, config checksum, output URI/checksums, counts và duration. Lỗi exit non-zero; output lỗi/chưa hoàn tất không bàn giao. Tái sử dụng stage chỉ khi code/contract/input/config khớp và validator vẫn pass.

Phân biệt các count ETL input, Silver/quarantine/duplicates, train users/products/interactions, evaluation users/missing predictions, generation users, served users và Firestore write/read-back. Không dùng một count thay cho tất cả.

## 5. Ownership và acceptance

| Ranh giới | Producer | Consumer / người xác nhận | Fixture chính |
|---|---|---|---|
| Bronze → Silver | M1 | M1; M2/M3 review field cần dùng | `bronze_fixture` |
| Silver → ML | M1 | M2 | `silver_ml_fixture` do M2 viết |
| Silver → analytics | M1 | M3 | `silver_fixture` do M3 viết |
| Top-K/popularity → serving | M2 | M3 | M3 định nghĩa nhu cầu, M2 cung cấp export example |

Mỗi contract cần field/type/nullability, ngữ nghĩa, timezone, grain/uniqueness, ordering, scope/version, error behavior, fixture/expected result/validator và reviewer. Checklist chi tiết ở [fixtures](../tests/fixtures/README.md). Handoff dùng [mẫu bàn giao](../docs/handoff_template.md).
