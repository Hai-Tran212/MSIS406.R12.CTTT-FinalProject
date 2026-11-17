# Fixture chung

Phase 0 đã có [bronze_fixture.csv](bronze_fixture.csv): 20 logical records tổng hợp, không trích dữ liệu thật. Có view/cart/purchase, hai tháng, null/invalid timestamp, event type rỗng/lạ, ID rỗng/sai, price rỗng/âm/NaN/±Infinity, duplicate chính xác (record 1 và 6), quoted comma/escaped quote, thiếu/thừa cột. Các event đầu có gap 29/30/31 phút và source session present/missing xen kẽ.

Giữ nguyên fixture này và evidence Phase 0: 18 records đủ 9 cột, 2 records sai số cột. Phase 1 bổ sung [bronze_contract_cases.csv](bronze_contract_cases.csv), 20 logical records gồm timestamp ties, mixed session trong 5 phút, null/literal `<NULL>` và `||`/field boundaries, multiline/Unicode, UTC midnight, IDs sai/overflow, outside-study-window, invalid duplicate và source session quá dài/tab/blank. Có một valid duplicate lặp qua hai files. Đây là dữ liệu tổng hợp, không chứa dữ liệu thật.

[bronze_expected.json](bronze_expected.json) chốt đầy đủ 18 Silver rows, 20 quarantine rows và counts cho cả hai CSV: **40 = 18 + 2 + 20**. Quarantine giữ parsed tokens/snapshot/typed values/diagnostics; không hứa byte-exact raw line. `_corrupt_record=null` ở oracle Python; Spark diagnostics sẽ được kiểm tra ở Phase 2. Thứ tự vật lý của output không thuộc contract.

[Data contract](../../configs/data_contract.yaml) giữ schema/rules; [validator](../../scripts/validate_fixture.py) dùng lại parsing/rules của profiler, giới hạn 200 synthetic records, đối chiếu expected trước và sau khi ghi JSON. Đây là oracle nhỏ cho việc phát triển, không dùng cho dataset thật hoặc thay pipeline Spark. Tests khóa counts, reasons, session IDs, fingerprint, schema và failure behavior độc lập với expected file. Xem [lệnh chạy Phase 1](../../docs/person1/ingestion/runbook.md#phase-1--contract-và-fixture) và [kết quả](../../docs/person1/ingestion/phase1_results.md).

Contract M1 đang chờ M2/M3 review. Chưa đánh dấu M02 hoàn tất ở cấp team; consumer validation còn thuộc bước tích hợp.

M2 đã thêm [silver_ml_fixture.json](silver_ml_fixture.json) gồm 27 synthetic
Silver events và [silver_ml_expected.json](silver_ml_expected.json) độc lập.
Bộ này kiểm tra temporal boundaries, weights/maps, cold cases, repeat purchase
và missing predictions. [Protocol M02](../../docs/ml/protocol.md) giải thích
windows, final-test policy, cách chạy validator và phần chờ M1/M3 review.

[popularity_expected.json](popularity_expected.json) tính tay scores, top-K và
metrics của weighted-popularity trên M02 development pairs. Đây là expected
nội bộ ML cho [baseline/evaluator](../../docs/ml/popularity.md), chưa phải fixture
serving/fallback được M3 chấp nhận.

[serving_export_fixture.json](serving_export_fixture.json) và
[serving_export_expected.json](serving_export_expected.json) là draft M2 → M3:
3 generation users, global fallback, raw BIGINT vượt `2^53`, ranks/ties và
negative ALS scores. Expected viết tay; [consumer checks/cách chạy](../../docs/ml/serving_export.md)
không cần dữ liệu thật. M3 review schema và fallback policy còn pending.

Phase 2 đã đối chiếu Spark/Parquet với toàn bộ expected bằng
[tests processing](../processing/test_bronze_to_silver.py). CSV fixtures được
khóa LF trong `.gitattributes`: tự đổi embedded LF thành CRLF sẽ thay field
value/fingerprint. Expected giữ nguyên. Xem [Phase 2 results](../../docs/person1/ingestion/phase2_results.md)
cho kết quả local và giới hạn cloud/consumer review.

| Fixture | Người viết expected result | Người review | Phải kiểm chứng |
|---|---|---|---|
| `bronze_fixture` | M1 | M2 review ML fields, M3 review analytics fields | Parse, quarantine, fingerprint, duplicate, session và reconciliation |
| `silver_ml_fixture` | M2 | M1 | Temporal boundaries, weights, maps, labels, cold/missing cases |
| `silver_fixture` | M3 | M1 | RFM/funnel, study window, session grain và denominators |
| `recommendations_fixture` + `popularity_fixture` | M3 xác định serving need; M2 cung cấp export schema/example | M2 + M3 | Raw-ID arrays, ordered ranks, K effective, fallback, activation/rollback |

Mỗi bộ phải commit fixture tổng hợp nhỏ + expected output + validator + lệnh chạy, có contract version và consumer acceptance. Không đặt dataset thật ở đây.

Coverage tối thiểu theo foundation guide: view/cart/purchase; event type null/unknown; price null/âm/NaN/vô cực; ID invalid; exact duplicate; timestamp ties; gap 29/30/31 phút; raw session present/missing xen kẽ; CSV quoted comma/escaped quote và thiếu/thừa trường; sự kiện trước/tại/sau ML cutoffs; known/unknown user/item; repeat purchase và missing prediction.

Fixture không thay thế ETL smoke sample, mẫu ML khoảng 1M giữ lịch sử user hoặc workload benchmark. Bắt đầu phát triển khi runtime/contract/direct fixture/expected result/validator của module đã sẵn sàng, không đợi dữ liệu thật của role khác.

Phase 3 có [pipeline_stage.py](pipeline_stage.py) và
[pipeline_stage.yaml](pipeline_stage.yaml): commands/validator tổng hợp rất nhỏ
để thử orchestration, failure, timeout và retry. Payload/counts là marker
synthetic, không phải output RFM/ALS/serving. Tests lifecycle giả lập ranh giới
`gcloud` và giữ mọi file trên local; không tạo resource GCP. Consumer nghiệp
vụ và validators thật vẫn do M2/M3 triển khai ở Phase 4.

[pipeline_ml_fixture.csv](pipeline_ml_fixture.csv) và
[pipeline_ml_input_manifest.json](pipeline_ml_input_manifest.json) thêm 20 raw
development events từ cases M02 để chạy Silver thật → ML thật → raw-ID export
qua runner. Analytics vẫn là placeholder; xem [config, CLI và acceptance scope](../../docs/ml/runner_integration.md).
CSV giữ LF, selection manifest chốt byte checksum. Không có final-window rows.
