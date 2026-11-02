# Fixture chung — từng owner triển khai W1

Phase 0 đã có [bronze_fixture.csv](bronze_fixture.csv): 20 logical records tổng hợp, không trích dữ liệu thật. Có view/cart/purchase, hai tháng, null/invalid timestamp, event type rỗng/lạ, ID rỗng/sai, price rỗng/âm/NaN/±Infinity, duplicate chính xác (record 1 và 6), quoted comma/escaped quote, thiếu/thừa cột. Các event đầu có gap 29/30/31 phút và source session present/missing xen kẽ.

Profiler đã kiểm tra 18 records đủ 9 cột và 2 records sai số cột. Đây là fixture ban đầu; expected Silver/quarantine và validator xử lý nghiệp vụ sẽ hoàn thiện ở Phase 1–2. Chưa đánh dấu M02 hoàn thành. [Runbook phase 0](../../docs/person1/ingestion/runbook.md) có lệnh chạy profiler và tests.

| Fixture | Người viết expected result | Người review | Phải kiểm chứng |
|---|---|---|---|
| `bronze_fixture` | M1 | M2 review ML fields, M3 review analytics fields | Parse, quarantine, fingerprint, duplicate, session và reconciliation |
| `silver_ml_fixture` | M2 | M1 | Temporal boundaries, weights, maps, labels, cold/missing cases |
| `silver_fixture` | M3 | M1 | RFM/funnel, study window, session grain và denominators |
| `recommendations_fixture` + `popularity_fixture` | M3 xác định serving need; M2 cung cấp export schema/example | M2 + M3 | Raw-ID arrays, ordered ranks, K effective, fallback, activation/rollback |

Mỗi bộ phải commit fixture tổng hợp nhỏ + expected output + validator + lệnh chạy, có contract version và consumer acceptance. Không đặt dataset thật ở đây.

Coverage tối thiểu theo foundation guide: view/cart/purchase; event type null/unknown; price null/âm/NaN/vô cực; ID invalid; exact duplicate; timestamp ties; gap 29/30/31 phút; raw session present/missing xen kẽ; CSV quoted comma/escaped quote và thiếu/thừa trường; sự kiện trước/tại/sau ML cutoffs; known/unknown user/item; repeat purchase và missing prediction.

Fixture không thay thế ETL smoke sample, mẫu ML khoảng 1M giữ lịch sử user hoặc workload benchmark. Bắt đầu phát triển khi runtime/contract/direct fixture/expected result/validator của module đã sẵn sàng, không đợi dữ liệu thật của role khác.
