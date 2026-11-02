# Phase 0 — kết quả profiling

Ngày: 2026-11-02 (Asia/Saigon). **Hoàn thành Phase 0 theo phạm vi sample**:
script đọc được input và xuất profile đã validate cho đúng records đã đọc.
Không kết luận toàn bộ source sạch hoặc hoàn thành các phase tiếp theo.

Evidence chính: [phase0-profile.json](../evidence/phase0-profile.json), profile
version 3, run `phase0-profile-20261102`, attempt `01`. [Runbook](runbook.md)
có command và chính sách parser. Chỉ đọc 10.000 logical records đầu mỗi file,
tổng **2.670.592 CSV bytes có buffering**; SHA-256 toàn source tắt.

## Đối chiếu plan và kỹ thuật

| Yêu cầu / nguồn | Triển khai và evidence |
|---|---|
| Personal Phase 0: source October–November, giữ raw | Hai CSV local giữ nguyên; tên source/URL/months trong config và profile. Size lấy từ filesystem metadata. |
| M1 Workstream A, Week 1: schema/date/type/count profile | Header đúng 9 fields, raw string schema; count, null/blank, date range UTC, event-type counts trong từng file. |
| Reference code 1: `sha256_file` | Giữ helper hashing theo chunks 8 MiB. Theo yêu cầu không đọc toàn 14,7 GB, whole-source hash chỉ khi bật `--checksum`; không dùng sample hash thay source checksum. |
| Workstream B: CSV-aware validation | CSV reader kiểm tra logical record, field count; quoted comma/escaped quote/multiline có tests; malformed records đếm riêng. |
| Workstream B: safe parsing và rules | Missing/unparseable/parseable tách biệt; UTC, event whitelist, IDs dương trong BIGINT, finite price >= 0. Health check Python có cùng rules cho mẫu; Spark Silver sẽ triển khai ở Phase 2. |
| Workstream B: fingerprint, dedup precedence, reconciliation | Fixed-order JSON và explicit null; valid duplicates tách invalid rows; assert/validator kiểm tra counts trước completed. Đây là metric của profiler, chưa tạo Silver/quarantine. |
| General plan 9.1: phân biệt mục đích mẫu | Profile prefix phục vụ Phase 0. Fixture tổng hợp dùng correctness tests; ETL coverage sample và ML sample giữ toàn user history thuộc Phase 2. |
| Personal Phase 0: raw fixture có valid/null/invalid/duplicate | 20 synthetic records: 14 invalid, 1 valid duplicate, 5 valid unique. Không cần input M2/M3. |

Profile bổ sung phân bố giá, cardinality, grouped null/error/duplicate metrics
theo ngày UTC và event type để hỗ trợ thiết kế ETL từ kết quả health check.
Không thêm dependency hoặc thay đổi Python/Java/Spark baseline.

## Kết quả mẫu thật

| Metric | October sample | November sample |
|---|---:|---:|
| Records kiểm tra | 10.000 | 10.000 |
| Malformed / invalid / unparseable | 0 / 0 / 0 | 0 / 0 / 0 |
| Valid duplicates sau bản đầu | 4 | 0 |
| Null category code | 3.277 (32,77%) | 3.741 (37,41%) |
| Null brand | 1.442 (14,42%) | 1.798 (17,98%) |
| Distinct users | 2.867 | 2.119 |
| Distinct products | 4.148 | 4.270 |
| Distinct category IDs / codes | 372 / 103 | 360 / 97 |
| Distinct brands | 671 | 664 |
| Price min / max | 0 / 2.574,07 | 0 / 2.574,07 |
| Price mean | 294,079982 | 302,422815 |
| Price median | 159,33 | 169,835 |
| Price p95 / p99 | 1.016,73 / 1.747,79 | 1.029,3815 / 1.750,11 |
| Zero price | 11 | 2 |
| Price ngoài Tukey 1,5×IQR bounds | 888 | 872 |
| Health status | warn | warn |

Price statistics dùng mọi giá trị finite parse được trong records đủ cột,
kể cả duplicate hoặc dòng sai rule khác; JSON ghi rõ denominator/scope.
Percentiles dùng linear interpolation tại `(n-1)*p`. Cardinality là số
giá trị khác nhau chính xác trong mẫu, không phải ước lượng population.

Các giá trị ngoài IQR chỉ là dấu hiệu phân bố cần xem xét; không tự loại
giá cao hoặc thay rules. Zero price hợp lệ theo config hiện tại. Null ở
brand/category code là warning; null ở required fields vẫn là lỗi. Chưa
impute, loại duplicate hay sửa source; policy Silver sẽ chốt ở Phase 1–2.

## Độ phủ và giới hạn

Mẫu có cả hai tháng và ba event types bắt buộc `view/cart/purchase`.
October phủ 2019-10-01 00:00:00–02:37:18 UTC; November phủ
2019-11-01 00:00:00–00:56:00 UTC. Chỉ thấy **2/61 ngày** trong study window;
JSON liệt kê 59 ngày chưa quan sát. Chưa thấy `remove_from_cart` trong mẫu;
type này vẫn được cho phép theo reference.

Sampling prefix không có bảo đảm đại diện toàn tháng. Profiling theo nhiều
ngày là bước cải thiện độ phủ khi có index/shards hoặc scan được kiểm soát;
không tự seek vào giữa CSV rồi coi physical line là logical record vì
source parser hỗ trợ multiline. Việc này không phải điều kiện hoàn thành
Phase 0 được nêu trong personal plan.

`sample_content_sha256` chỉ băm canonical parsed records đã đọc, theo thứ tự,
không gồm header; không chứng nhận các bytes còn lại. Profile v1/checksums
và health report v2 giữ làm lịch sử; profile v3 là evidence hiện tại.

## Kiểm tra và bước tiếp theo

Trong runtime Docker đã khóa: **43 tests passed**, Black/Flake8 đạt.
Đã chạy profiler v3 trên hai file thật và fixture; validator kiểm tra
schema, reconciliation, parseability totals, date/type groups, finite-price
counts và digest mẫu trước `status=completed`. Fixture có `health=fail`
là kết quả đúng với dữ liệu lỗi cố ý tạo.

Phase 1 nhận raw fixture và profile v3 để hoàn thiện data contract,
data dictionary, expected Silver/quarantine và validator. Không thiếu
input bên ngoài cho bước này. Chưa đánh dấu Phase 1/2 hoặc cloud smoke pass.
