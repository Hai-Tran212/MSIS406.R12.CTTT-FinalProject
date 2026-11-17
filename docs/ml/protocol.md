# M02 — Evaluation protocol và Silver ML fixture

**Trạng thái: draft đã có kiểm chứng local, chờ M1/M3 review.** M2 chịu trách
nhiệm protocol/fixture; M1 review input Silver và M3 review ý nghĩa đánh giá.
Chưa xác nhận consumer acceptance, dữ liệu thật hoặc final-test execution.

## Intuition và phạm vi

Mô hình chỉ được học từ quá khứ. Sau cutoff, một purchase có thể trở thành
label nhưng không được quay lại thay đổi train preference, candidate set hoặc
ID mappings của cùng thí nghiệm. Người dùng có label hợp lệ vẫn phải được
đánh giá nếu mô hình không trả recommendation.

[Protocol YAML](../../configs/evaluation_protocol.yaml) là nguồn tham số.
[Loader](../../src/models/protocol.py) kiểm tra chính sách hỗ trợ, UTC,
chronology và checksum metadata của final window. Bản M02 chọn baseline-only:
không tuning, một cấu hình ALS sẽ được khai báo ở bước model trước khi xem
final-test metrics. Nếu cần tuning, phải thiết kế/review protocol version mới
với validation riêng; không tái sử dụng final test để chọn model.

## Cấu hình đề xuất

| Mục | Lựa chọn |
|---|---|
| Objective | Purchase tương lai cho known users; repeat purchase được giữ |
| K | 10; số item khả dụng có thể nhỏ hơn K |
| Weights | view=1, cart=3, purchase=5, remove_from_cart=0 |
| Train interactions | Tổng weight theo raw user/product, chỉ trong train window |
| Candidates / known users | Items/users có positive train interaction |
| Mappings | Raw BIGINT → indexed int32, sort raw IDs để fixture tái lập |
| Labels | Distinct purchase items thuộc candidates, cho known users |
| Primary evaluation users | Known users có ít nhất một eligible label, chốt trước predictions |
| Missing predictions | Danh sách rỗng; đóng góp zero, vẫn giữ trong mẫu số |
| Metrics | MAP@K, Recall@K, catalog coverage trên predictions của evaluation users |

Mọi khoảng thời gian dùng UTC và `[start, end)`:

| Thí nghiệm | Train | Holdout |
|---|---|---|
| Development | 01/10–01/11/2019 | 01/11–15/11/2019 |
| Final refit/test | 01/10–15/11/2019 | 15/11–01/12/2019 |

Final refit dùng lại development holdout như lịch sử đã qua, nhưng không
đọc final window. Windows là đề xuất dựa trên scope hai tháng, chưa được
chọn bằng metric thật. Sample prefix của M1 chưa đủ chứng minh độ phủ cho
toàn bộ protocol. Mappings production cần được version/persist và kiểm tra
integer range; chi phí global sort phải đo ở pilot, oracle không xác nhận scale.

Cold users/items được đếm trên distinct purchase pairs trước eligibility
joins. Một pair có thể cold cả user lẫn item; không cộng hai count để suy ra
số pair bị loại. Known user chỉ có cold-item labels nằm ngoài primary
population và được ghi trong `excluded_label_users`.

## Fixture và expected results

[Fixture](../../tests/fixtures/silver_ml_fixture.json) có 27 events tổng hợp.
Mỗi record có `case` để giải thích tình huống và `event` chứa đầy đủ Silver
fields theo [contract M1](../../configs/data_contract.yaml). Raw user/product
IDs lớn hơn int32 giúp phát hiện việc cast raw ID thay vì dùng mappings.
Fingerprints được tạo từ synthetic raw snapshots, sessions theo contract M1.

[Expected JSON](../../tests/fixtures/silver_ml_expected.json) được tính độc
lập với oracle: khóa exact splits, interactions, maps, candidates, labels,
cold counts và paired predictions. Không tự sinh expected từ implementation
để làm tests pass.

| Kết quả synthetic | Development | Final synthetic |
|---|---|---|
| Train / holdout events | 10 / 10 | 20 / 7 |
| Positive interactions | 6 | 12 |
| Train users / items | 3 / 3 | 5 / 5 |
| Evaluation users | 2 | 3 |

Ví dụ development: user 0 có relevant item ở rank 2 nên AP=1/2, recall=1;
user 1 thiếu prediction nên cả hai bằng 0. Mean MAP@10=0.25 và Recall@10=0.5.
Đây là số học trên synthetic lists, không phải chất lượng ALS/popularity.
Predictions của generated user ngoài evaluation population không tăng catalog
coverage. [Spark RankingMetrics](https://spark.apache.org/docs/3.5.7/api/python/reference/api/pyspark.mllib.evaluation.RankingMetrics.html)
là tham chiếu API; integration tests đối chiếu với Spark 3.5.3 đã khóa của repo.

## Chạy và đọc code

Đọc theo thứ tự: protocol YAML → loader → named fixture cases → expected JSON
→ [oracle](../../scripts/validate_ml_fixture.py) → [tests](../../tests/models/test_protocol_fixture.py).
Comments/docstrings bắt đầu bằng intuition trước khi giải thích chi tiết.

```powershell
docker compose run --rm -T dev python scripts/validate_ml_fixture.py
powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/verify.ps1 -Scope ml
```

Oracle chỉ đọc fixture JSON có marker `synthetic_only`, tối đa 200 records /
128 KiB; so sánh toàn bộ expected, trả nonzero khi sai và không ghi artifacts.
Oracle không thay thế [Spark development preparation](preparation.md), training
CLI hoặc kiểm chứng real-data integration.
Tests thuần Python cũng chạy bằng interpreter của project với
`python -m pytest -q tests/models/test_protocol_fixture.py`; metric-reference
tests dùng Docker vì cần Spark/Java đúng baseline.

## Final-test policy và phần chờ review

`window_sha256` khóa timezone/start/end của final window bằng canonical JSON
(sorted keys, compact separators, UTF-8). `data_sha256=null` vì chưa có accepted
real input. Checksum metadata phát hiện thay đổi boundary, không phải chữ ký
phê duyệt hay quyền truy cập filesystem. Full protocol/config và input identities
phải được ghi trong manifest khi triển khai stage thật.

Development không được đọc real final-test labels/metrics. Trước final run cần
record code SHA, protocol checksum, input manifest checksum, mappings checksum
và model parameters đã freeze. Exact rerun chỉ để tái lập cùng code/config/data,
có log; không dùng kết quả để chọn lại model. Named final-window cases trong
fixture chỉ kiểm tra semantics trên synthetic data và không mở test thật.

M1 cần review schema/typed fields/session semantics và chạy consumer integration
với Silver thật. M3 cần review objective, weights, windows, candidates, cold
exclusions, metric denominators và repeat-purchase policy. M2 cập nhật status
sau khi có review thực tế; chưa đánh dấu M02 hoàn tất cấp team.
