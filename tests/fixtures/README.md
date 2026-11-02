# Fixture chung — từng owner triển khai W1

Hiện chưa có fixture nghiệp vụ hoặc validator chạy được. Thư mục này quy định trách nhiệm và cách nghiệm thu theo plan, không đánh dấu M02 đã hoàn thành.

| Fixture | Người viết expected result | Người review | Phải kiểm chứng |
|---|---|---|---|
| `bronze_fixture` | M1 | M2 review ML fields, M3 review analytics fields | Parse, quarantine, fingerprint, duplicate, session và reconciliation |
| `silver_ml_fixture` | M2 | M1 | Temporal boundaries, weights, maps, labels, cold/missing cases |
| `silver_fixture` | M3 | M1 | RFM/funnel, study window, session grain và denominators |
| `recommendations_fixture` + `popularity_fixture` | M3 xác định serving need; M2 cung cấp export schema/example | M2 + M3 | Raw-ID arrays, ordered ranks, K effective, fallback, activation/rollback |

Mỗi bộ phải commit fixture tổng hợp nhỏ + expected output + validator + lệnh chạy, có contract version và consumer acceptance. Không đặt dataset thật ở đây.

Coverage tối thiểu theo foundation guide: view/cart/purchase; event type null/unknown; price null/âm/NaN/vô cực; ID invalid; exact duplicate; timestamp ties; gap 29/30/31 phút; raw session present/missing xen kẽ; CSV quoted comma/escaped quote và thiếu/thừa trường; sự kiện trước/tại/sau ML cutoffs; known/unknown user/item; repeat purchase và missing prediction.

Fixture không thay thế ETL smoke sample, mẫu ML khoảng 1M giữ lịch sử user hoặc workload benchmark. Bắt đầu phát triển khi runtime/contract/direct fixture/expected result/validator của module đã sẵn sàng, không đợi dữ liệu thật của role khác.
