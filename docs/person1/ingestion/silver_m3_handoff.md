# M1 → M3 — local Silver handoff

Ngày kiểm chứng: **11/11/2026**, Asia/Saigon. Producer **M1**, consumer **M3**.
Trạng thái: **producer verified; consumer acknowledgement pending**.
Đây là prerequisite local của Phase 4/M04, chưa phải end-to-end hoặc cloud acceptance.
Review/checks được thực hiện với AI hỗ trợ; independent PR review vẫn cần theo
[quy trình repository](../../repository_setup.md).

## Artifact để bàn giao

Gói local: `artifacts/handoffs/silver-m3-20261111/silver-handoff.zip`.
Kích thước **2.081.992 bytes**, **17 files**; SHA-256:

```text
2479f4cb12e9340035c875a0a2b69de9aac366c05d908e33ffcbe783f7b5a0c8
```

Bundle giữ nguyên các paths tương đối với root repo:

| Artifact | Path trong archive |
|---|---|
| Silver | `artifacts/run_id=phase2-real/stage=bronze_to_silver/attempt_id=01/silver/` |
| Quarantine | Cùng attempt, thư mục `quarantine/` |
| Completed manifest | Cùng attempt, file `manifest.json` |
| Bounded raw sample + selection manifest | `data/samples/run_id=phase2-real/stage=etl_sample/attempt_id=01/` |
| Config snapshots | `configs/project.yaml`, `configs/data_contract.yaml`, `configs/sampling.yaml` |
| Source package thực sự đã chạy | `artifacts/phase2-package/project.zip` |

Manifest SHA-256:
`066db106a0d3045a588ffa7959f8743b14d250587064a43997e56d8679b7dd9a`.
`status=completed`, `stage=bronze_to_silver`, `run_id=phase2-real`,
`attempt_id=01`, `contract_version=1.0.0`.

Raw sources nhiều GB không được kèm theo; archive chỉ chứa sample đã chọn và
các references cần để validate handoff. Không có credentials. Dữ liệu, archive
và model/package output tiếp tục được Git ignore theo rule project.
Commit/pull code **không chuyển archive** sang máy M3. Cần chuyển riêng file zip
qua kênh được team cho phép; chưa ghi nhận upload hoặc M3 đã nhận.

## Provenance và config snapshot

Run gốc ngày 04/11 vẫn giữ nguyên manifest/output. `configs/project.yaml` trong
checkout hiện tại đã đổi BigQuery route, nên validator chạy tại root checkout
sẽ báo checksum mismatch với run cũ. Bundle khôi phục **đúng bytes config gốc**
từ `artifacts/phase2-package/project.yaml` vào root snapshot riêng. SHA-256:
`664db359ebe183e65023a7d3de4d0e31e0b97c51a40d9eed58fd723290ce854f`.
Không đổi config dùng chung hoặc sửa checksum trong completed manifest.

`code_sha=3187ee815cd02923ee1eed0a44dc169fc3d25dc9` là base HEAD lúc chạy;
source Phase 2 khi đó chưa commit. Identity code đã chạy là zip trong manifest,
SHA-256 `a8db72e856a11ba7d6bd95f5a62b5a2d2d7f212c6ce921939e95733cd9dd9ead`.
Không coi HEAD hiện tại là code identity của run cũ. Runtime read-back lần này
là image local đã khóa, Spark **3.5.3**, UTC.

## Kết quả read-back và phạm vi dữ liệu

Archive đã giải nén vào một thư mục nhận độc lập; validator metadata/checksum
và `processing.bronze_to_silver.validate_outputs` đã chạy trên Parquet thật.
Các checks gồm schema/types, forbidden nulls, counts, fingerprint uniqueness,
UTC event date và reconciliation. Evidence máy đọc được tại
[silver-m3-handoff.json](../evidence/silver-m3-handoff.json).

Regression: `docker compose run --rm -T dev pytest -q -p no:cacheprovider tests`
đạt **124 passed** (JUnit tại `artifacts/handoffs/silver-m3-20261111/tests-docker.xml`).
Windows có 4 builder tests và 16 M3 fixture/serving tests đạt; Black/Flake8 cho
builder/tests mới và repository check đạt. Tests builder bao phủ config drift,
checksum tampering, immutable output và giải nén mà không cần full raw source.

CI đầu của PR #5: Windows pip/uv và repository check đạt; Linux Spark có
8 mock cleanup tests lỗi `PermissionError` khi ghi `artifacts/pipeline-logs`.
Workflow đã được sửa để truyền UID/GID thật của runner qua `LOCAL_UID`/
`LOCAL_GID` cho image build và Compose runtime. Không thêm fallback logs hoặc
đổi lifecycle logic; kết quả CI sau sửa được theo dõi trong PR.

| Count | Kết quả |
|---|---:|
| Raw events | 20.000 |
| Silver events | 19.996 |
| Duplicates removed | 4 |
| Quarantine events | 0 |
| Silver 2019-10-01 | 9.996 |
| Silver 2019-11-01 | 10.000 |
| Silver view / cart / purchase | 19.586 / 190 / 220 |

Study window khai báo: **[2019-10-01, 2019-12-01) UTC**. Sample lấy 10.000
logical records đầu mỗi source October/November, thực tế chỉ có hai ngày
01/10 và 01/11. Không đủ coverage 61 ngày, không giữ toàn bộ user history từ
source gốc, không đại diện pilot ~1M/full-source hoặc final ML evaluation.
RFM/funnel từ sample chỉ dùng thử tích hợp; không báo thành kết quả hai tháng.

## Review producer M1 cho Silver fields của M3

Đã đối chiếu đủ 12 required fields trong `configs/analytics.yaml` với contract
và schema Parquet read-back. M1 xác nhận compatibility trong phạm vi sau:

| Fields | Type / ngữ nghĩa |
|---|---|
| `event_time` | Timestamp UTC |
| `event_type` | String action đã validate/trim |
| `price` | Double hữu hạn, >= 0; purchase-event value, không phải accounting revenue |
| `user_id`, `product_id`, `category_id` | Positive BIGINT, giữ raw IDs |
| `user_session` | String session suy ra theo user; gap > 30 phút mới mở session |
| `source_user_session` | String nullable từ source, chỉ audit; không thay derived session khi tính frequency |
| `event_date` | Date UTC từ `event_time`, partition column |
| `category_code`, `brand` | String; null/blank chuẩn hóa thành literal `unknown` bởi M1 |
| `event_fingerprint` | String SHA-256 64 ký tự, unique trong accepted snapshot |

Physical Parquet read-back đánh dấu fields nullable; producer đã kiểm tra
không có null ở các field bị contract cấm null. Consumer không dựa riêng vào
Spark schema nullable flag để suy ra dữ liệu vi phạm contract.

Study window M3 và `reference_date=2019-12-01` tương thích scope October–November.
M3 phải giữ category literal `unknown` đã nhận từ Silver; `__unknown__` trong
config analytics chỉ là fallback riêng khi consumer gặp giá trị thiếu.
RFM frequency dùng distinct purchase **derived sessions**.

`review_status.approved=true` trong analytics config chỉ xác nhận **technical
compatibility phía producer M1**. M3 vẫn sở hữu business logic/thresholds,
consumer validation và acceptance trên sample thật. Data contract chung vẫn
`pending_consumer_review`; không tự freeze thay M2/M3.

## Decisions và acknowledgement còn chờ

- BigQuery route hiện chọn `gcs_parquet_load_api`; vẫn
  `selected_pending_cloud_validation`. Bundle dùng config lịch sử với route null;
  đó là provenance của run local cũ, không thay quyết định route hiện tại.
- Python/Java/Spark dùng environment lock hiện có; Dataproc runtime, quyền và
  dependency distribution thật còn cần cloud smoke/cleanup proof.
- Dates chính thức, budget/capacity, IAM/Billing và resource names cần team
  xác nhận trong các file chung; không tự điền giá trị hoặc nhận đã được duyệt.
- M3 xác nhận đã nhận archive và chạy validator/consumer trên exact manifest;
  ghi command, counts/output và ngày acceptance. Trạng thái hiện tại: **pending**.

Lệnh build/nhận/validate ở [runbook handoff](runbook.md#handoff-silver-local-m1--m3).
AI hỗ trợ builder/tests/review và tài liệu; số liệu/checks ở trên được lấy từ
archive thực đã kiểm chứng, không thay human PR approval hoặc consumer acknowledgement.
