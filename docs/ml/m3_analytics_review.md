# M2 review: analytics draft sau merge main

Ngày review: 2026-11-11. Source M3: `504d80b`, được đưa vào main tại
`f12d923`; merge vào M2 tại `4fc6a10`. Owner analytics: M3; reviewer Silver:
M1; M2 kiểm tra consistency với producer contract và ranh giới ML.

Kết luận: merge không conflict, nhưng draft này **chưa đủ để xác nhận shared
Silver/analytics acceptance**. Review chỉ đọc 20 synthetic rows; không dùng
dataset thật, cloud hoặc real final-test data. Giữ nguyên source/expected M3
để owner sửa theo định nghĩa đã thống nhất.

## Schema và session

Đối chiếu [producer contract](../../configs/data_contract.yaml),
[analytics draft](../../configs/analytics.yaml) và
[fixture M3](../../tests/fixtures/silver_fixture.csv):

- Fixture có 12 cột; shared Silver có 13 cột, gồm
  `source_user_session_valid`. `required_fields` của analytics có thể là subset
  cần dùng, nhưng không thay thế full Silver schema cho producer hoặc ML.
- Toàn bộ 20 fingerprints là placeholders `fp_001`…`fp_020`; shared Silver
  yêu cầu lowercase SHA-256 dài 64 ký tự từ parsed raw fields. Không thể suy
  ra fingerprint đúng từ Silver đã normalize; cần raw fixture tương ứng hoặc
  output của producer. Không hash các dòng Silver để thay thế raw fingerprint.
- Session được derive trên **mọi event của từng user**, theo timestamp và
  fingerprint; chỉ mở session mới khi gap **lớn hơn** 1.800 giây.

| Event marker | Gap với event trước của user | Fixture ghi | Theo producer |
|---|---:|---|---|
| `fp_005` | 35 phút | `2-00000001` | `2-00000002` |
| `fp_012` | 60 phút | `5-00000001` | `5-00000002` |
| `fp_014` | 40 phút | `6-00000001` | `6-00000002` |
| `fp_016` | 60 phút | `7-00000001` | `7-00000002` |

Fixture có thể dùng làm ví dụ analytics sau khi ghi rõ phạm vi, nhưng hiện
không phải input shared Silver hợp lệ cho `models.preparation.validate_silver`.

## RFM và funnel

[Expected M3](../../tests/fixtures/silver_expected.json) chưa khớp chính
[định nghĩa analytics](../../configs/analytics.yaml):

- Reference date là **2019-11-30**. Recency của users 1–5 lần lượt phải là
  **60, 59, 56, 51, 50** ngày; expected hiện ghi **29, 28, 25, 20, 19**.
- Frequency đếm distinct **purchase sessions**, không đếm purchase events.
  User 3 có hai purchases cách 20 phút, user 8 cách 10 phút: mỗi user chỉ có
  **1** session. Expected ghi 2 cho cả hai. Users 5 và 7 thực sự có 2 sessions
  theo gap 60 phút, nhưng fixture đang gắn cùng session ID; cần sửa input trước.
- Monetary tổng purchase prices khớp cho cả 8 purchase users. Các score chưa
  nhất quán với thresholds. Ví dụ `99.90 >= 50` và `< 150` tương ứng M-score 3
  nếu các lower bounds 10/50/150/300 là inclusive; expected user 1 ghi 2.
- Funnel grain `2019-11-30/books` có **3** purchases: một của user 6 và hai
  của user 7; expected ghi 2. Zero-denominator policy `null` khớp ở các nhóm
  có trong expected.
- CSV có 8 date/category grains, expected chỉ có 3. Nếu expected là full
  output, còn thiếu `2019-10-05/beauty`, `2019-10-10/apparel`,
  `2019-10-11/sports`, `2019-11-30/games`, `2019-11-30/home`.
  Nếu chỉ kiểm tra subset, cần khai báo và có test cho full output riêng.

Bảng tham chiếu dưới đây dùng session đúng theo producer, recency tính theo
UTC date; recency upper bounds inclusive và frequency/monetary lower bounds
inclusive. Đây là **cách diễn giải cần M3 xác nhận**, không phải thay expected:

| User | Recency | Frequency | Monetary | R/F/M |
|---|---:|---:|---:|---|
| 1 | 60 | 1 | 99.90 | 1/2/3 |
| 2 | 59 | 1 | 49.50 | 1/2/2 |
| 3 | 56 | 1 | 49.98 | 1/2/2 |
| 4 | 51 | 1 | 79.00 | 1/2/3 |
| 5 | 50 | 2 | 270.00 | 1/2/4 |
| 6 | 0 | 1 | 20.00 | 5/2/2 |
| 7 | 0 | 2 | 60.00 | 5/2/3 |
| 8 | 0 | 1 | 20.00 | 5/2/2 |

Có thể đối chiếu độc lập bằng cách group CSV theo user, sort toàn bộ events
để derive session; lọc purchase rồi lấy distinct session count, tổng `price`
theo decimal và ngày mua cuối; funnel group theo date/category và đếm events.
Không cần Spark hoặc dữ liệu ngoài fixture để kiểm tra các ví dụ trên.

## Ranh giới ML và phần cần hoàn tất

- Study months 10–11/2019 và funnel/RFM dùng derived sessions tương thích với
  ý định của producer. Analytics được phép đọc cả study window; ML development
  vẫn chỉ đọc các partition trước 2019-11-15 theo protocol riêng.
- Fixture M3 có **12 train events, 0 development-holdout events và 8 synthetic
  final-window events**. Nó không thay thế M02 fixture hoặc chứng minh ranking
  metrics. Review synthetic rows không mở quyền truy cập real final test.
- `pipeline_ml_local.yaml` vẫn dùng analytics placeholder. Merge config/fixture
  không triển khai analytics stage hoặc thay đổi raw-ID export M2 → M3.
- Chưa có module/tests analytics nghiệp vụ sử dụng các file mới. Vì vậy
  `verify.ps1 -Scope all` pass chỉ xác nhận regression của code hiện có, không
  đồng nghĩa draft analytics hoặc M3 consumer đã accepted.

M3 cần sửa/chốt fixture và expected, khai báo score boundaries và full-output
policy, thêm validator/tests RFM/funnel. M1 xác nhận schema/fingerprints/sessions.
Sau đó mới nối analytics thật vào runner và kiểm chứng read-back/manifest;
không đánh dấu `review_status.approved` trước các bước này.

## Kiểm chứng sau merge

Tự chạy ngày 2026-11-11 tại `4fc6a10`: `scripts/verify.ps1 -Scope all` pass
quality, Spark smoke và **245 Python tests** trong 490,23 giây; có 2 cảnh báo
deprecation PySpark SQLContext từ tests tham chiếu metrics hiện có.
`tests/harness/test_repository_tools.ps1` pass **25 host-tooling assertions**.
Runtime: Python 3.11.14, Java 11.0.29, PySpark 3.5.3.
Đây là regression evidence của code hiện có, không phải analytics acceptance.
