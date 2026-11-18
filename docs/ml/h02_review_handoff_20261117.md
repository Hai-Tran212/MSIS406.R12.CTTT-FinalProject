# H02 — M2 bàn giao kiểm tra và đề xuất cohort trước comparison

Ngày: **17/11/2026**, Asia/Bangkok. Người gửi: M2. Người nhận: M1 và M3.
Update 18/11: đường generation mới được mô tả tại
[eval-only generation](eval_only_generation.md). Các dòng "chưa implement"
bên dưới ghi trạng thái tại lúc đóng gói 17/11; ZIP cũ được giữ nguyên.
Đây là bàn giao kết quả kiểm tra dữ liệu/preparation và đề xuất quyết định
thực nghiệm. **H03 model comparison và H04/F05 reproduction chưa hoàn tất.**

## Trạng thái cần thống nhất

| Nội dung | Trạng thái thực tế |
|---|---|
| Source tích hợp local | `eeb9e52fda2f54159ddbbb61318c3c6cb597f908`, fast-forward từ `22a17ff`; chưa push M2 |
| File mới của M2 | Tại lúc tạo gói, EDA scripts/test, report, evidence và figures là working-tree additions trên base trên; checkpoint commit sau đó lưu công việc, không thay source base/artifacts đã ghi |
| H02 v3 manifests / payload / lineage v2 → v3 | M2 đã kiểm tra kỹ thuật độc lập, PASS trong phạm vi đã ghi |
| EDA và preparation trên dữ liệu thật | Hoàn tất, đọc lại năm bảng PASS |
| H02 v3 cho comparison chính thức | M2 đề nghị chưa chốt; xử lý cỡ evaluation population trước |
| Mục tiêu 100–200 evaluation users | Đề xuất lập kế hoạch, chưa được cả nhóm chấp thuận; không phải ngưỡng thống kê bảo đảm chất lượng |
| Generation chỉ cho evaluation users | Đề xuất của M2, **chưa implement**; caller/guards/validators hiện vẫn dùng all-train generation |
| Model fit / metrics so sánh / independent rerun M3 | Chưa chạy; chưa có model/predictions/metrics để bàn giao H03 |

Đạt guard kỹ thuật không tự đóng nghiệm thu chất lượng. Gói này không quy kết
H02 lỗi schema/lineage; vấn đề đang cần quyết định là độ vững của thực nghiệm
và sự phù hợp giữa cohort, generation scope và tài nguyên.

## Bằng chứng và artifacts gửi chung

| Thành phần | M1 dùng để | M3 dùng để |
|---|---|---|
| EDA report `h02_eda_preparation_20261117.md`, 5 PNG/SVG, aggregate JSON/CSV trong received packet | Đối chiếu cohort/quality trước mở rộng | Review coverage, activity, category/price, limitations |
| Aggregate evidence `evidence/h02_eda_preparation_20261117.json` trong received packet | Kiểm input/protocol/counts/runtime | Trace số liệu và định nghĩa populations; chưa điền model-results table |
| Preparation completed manifest và 5 Parquet tables | Kiểm wiring/input của ML | Kiểm denominator, labels, mappings và số users bị loại |
| Independent preparation read-back JSON | Đối chiếu checksum/counts/weight totals | Xác nhận evidence của M2; không thay cho independent rerun của M3 |
| H02 consumer audit: payload, lineage, readiness, coverage | Xác nhận tiếp nhận kỹ thuật | Cơ sở review F01/F02; không tự gọi là M3 acceptance |
| Exact source base, EDA overlay và runtime/config | Xác định code thực dùng | Có thể đọc/validate receipt bằng đúng mount |

Gói gửi được chuẩn bị tại
`artifacts/handoffs/m2-h02-review-20261117/attempt-01/m2-h02-review-20261117.zip`.
ZIP và file `.sha256` ở cùng thư mục. Gói có `receipt.json` liệt kê checksum
từng file, hai tin nhắn riêng và một `receiver/` chứa source/input/output cần
để kiểm các receipts. Không gửi kèm CSV gốc nhiều GB, caches, credentials,
model hoặc serving outputs. Không đưa folder dữ liệu vào Git.

Gói chưa được gửi qua kênh bên ngoài. Người nhận phải thực sự tải/giải nén;
đường dẫn trên máy M2 hay một `git pull` không tự chuyển dataset/artifacts.

### Số liệu đã xác minh

| Đại lượng | H02 v3 |
|---|---:|
| Raw selected events / selected users | 8.419 / 567 |
| Silver / duplicates / quarantine | 8.412 / 7 / 0 |
| Train / holdout events | 5.388 / 3.024 |
| Positive train interactions | 3.017 |
| Train users / candidate items | 410 / 2.380 |
| Raw holdout purchase users / excluded label users | 25 / 14 |
| Evaluation users / eligible purchase pairs | **11 / 15** |
| Current all-train projected scoring pairs | **975.800** |
| Hypothetical eval-only pairs on the same v3 | **26.180**, chưa phải workload đã thực thi |
| EDA / preparation / independent read-back commands | 62,54 / 57,09 / 29,23 giây |

Coverage: 45 ngày, 312 category IDs, 94 category-code groups gồm `unknown`.
`unknown` chiếm 37,16% events; 6 users hoạt động nhất chiếm 17,74% events.
Median price 169,92 và 9 zero-price events được giữ theo contract. Chưa đo
model/scoring time hoặc peak RAM; không lấy preparation time làm ALS time.

Input Silver manifest SHA-256:
`2b031731e13e1c4ed21c9b6855ced9bdede90084674d873c83d3aba9552ac0a6`.
Preparation manifest SHA-256:
`354e8cb7f0101cfa074d3e3c694f72fc665bde5191328bc85084e2f7378ae875`.

## Cần M1 phản hồi

1. Thống nhất v3 là evidence kỹ thuật/EDA/preparation, chưa chốt làm input
   comparison chính thức theo định hướng hiện tại của M2.
2. Cùng M2/M3 chốt mục tiêu evaluation population và criteria coverage trước
   fit; đề xuất ban đầu 100–200 eligible users cần kiểm feasibility, không
   được hiểu là tiêu chuẩn đã phê duyệt hoặc cỡ mẫu đủ về thống kê.
3. Đề xuất cohort version mới bằng fixed user-hash policy, giữ toàn bộ history
   trong development window. Ghi cấu hình/hash/buckets/window/run/attempt và
   lý do sizing; không chọn user theo model quality hoặc theo việc user đó có
   label thuận lợi. V2 vẫn có 11 evaluation users nên quay lại v2 chưa đủ.
4. Phối hợp ngân sách với M2 **trước lần quét nguồn tốn thời gian**. Sau khi
   eval-only mode được implement/validate, preflight theo `U_eval × I`; giữ
   train-interaction cap và không tự tăng caps/cắt catalog hoặc evaluation
   users cho vừa tài nguyên. Catalog có thể lớn lên nên target users chưa bảo
   đảm khả thi; nếu vượt budget, cả nhóm phải ghi quyết định tradeoff rõ ràng.
5. Khi cohort mới đạt tiêu chí đã thống nhất, giao accessible Silver thật,
   selection/Silver manifests, config/package snapshots, checksums, counts,
   coverage và cold/exclusion diagnostics. Giữ nguyên artifacts v1/v2/v3.

M1 trả lời tối thiểu: policy/version dự kiến, tiêu chí đã thống nhất hay cần
điều chỉnh, dự kiến thời gian quét/chuyển dữ liệu và dependency đang vướng.
Chưa có quyết định chung thì không tự ghi F01/F03 đã nghiệm thu chất lượng.

## Cần M3 phản hồi

1. Review EDA/subset: coverage đa dạng đến mức nào, activity/category skew,
   tỷ lệ unknown/cold/excluded và nhóm nào chưa được đại diện. Không coi hash
   sampling hoặc 45 ngày phủ đủ là tự chứng minh representativeness.
2. Thống nhất đề xuất chưa chốt 11 users / 15 pairs cho comparison chính thức;
   cùng M1/M2 xác định tiêu chí cohort thực dụng, không mặc định 100–200 đủ
   thống kê và không yêu cầu ALS phải thắng popularity để nghiệm thu.
3. Review phạm vi metric khi generation chỉ cho eval users: MAP@10/Recall@10
   vẫn dùng toàn bộ eligible users, missing predictions góp zero; hai phương
   pháp dùng cùng catalog/K/labels/seen policy. Coverage@10 phải ghi rõ user
   scope, không trộn với coverage từ all-train generation của run cũ.
4. Dùng số liệu hiện tại cho phần data/methods/limitations, chưa dùng làm bảng
   kết quả hai model hay evidence F05. Chuẩn bị review H03 và independent rerun
   sau khi nhận input/code/config/outputs mới đã chốt.

M3 trả lời tối thiểu: nhận xét coverage, đề xuất tiêu chí evaluation population,
metric-scope concerns và phần còn cần M1/M2 làm rõ trước experiment freeze.

## Phần M2 đảm nhiệm tiếp

- Thiết kế thay đổi tối thiểu cho comparison-only generation theo plan mới:
  train trên toàn bộ interactions; giữ model validation trên toàn bộ train
  population; score **toàn bộ** frozen evaluation users cho cả ALS/popularity.
- Đồng bộ config/caller, readiness, resource guards, receipts/validators,
  counts và regression tests; giữ historical/default workflow. Không viết
  scorer mới hoặc bỏ total-work guard. Chưa có thay đổi này trong gói hiện tại.
- Sau khi nhận cohort mới và quyết định review: chạy lại EDA/readiness và
  preparation; freeze input/protocol phù hợp rồi mới chạy comparison chính
  thức, đọc lại metrics/predictions và bàn giao H03.
- Giữ K=10, weights 1/3/5/0, train/holdout UTC, candidate/repeat/missing/cold
  policies. Không mở final test, tuning theo model metrics hoặc serving/cloud.

## Tin nhắn gửi M1

M1 ơi, mình gửi kết quả M2 kiểm tra H02 v3 và đề xuất chốt lại cohort trước
comparison chính thức.

H02 v3 đã PASS kiểm tra checksum/manifests, lineage v2 → v3, EDA và preparation
trên máy mình. Đã có 5 bảng preparation thật và lượt read-back độc lập PASS:
3.017 interactions, 410 train users, 2.380 items, 11 evaluation users và
15 eligible purchase pairs. Source base là eeb9e52; file mới nằm trong gói
đính kèm, chưa push. Chưa fit model hoặc có metrics ALS/popularity.

Vấn đề cần chốt là tập đánh giá còn nhỏ. Mình đề xuất giữ v3 làm evidence kỹ
thuật, mở rộng cohort trước khi lấy comparison làm kết quả chính. Mục tiêu
ban đầu để cả nhóm bàn là khoảng 100–200 eligible users; đây chưa phải ngưỡng
thống kê hay tiêu chí đã được duyệt. Quay lại v2 vẫn có 11 users nên chưa giải
quyết được vấn đề.

Code hiện score toàn train users, v3 đã gần cap 1 triệu pairs. Phần M2 mình sẽ
phụ trách thay đổi tối thiểu để vẫn train toàn interactions nhưng chỉ generate
cho toàn bộ frozen evaluation users, đồng bộ guards/receipts/tests. Thay đổi
này chưa implement; cần phối hợp preflight trước lần quét/cohort mới, không
chỉ tăng caps hoặc thu nhỏ cohort để vừa all-train scoring.

Nhờ M1 cùng M3 chốt tiêu chí population/coverage và đề xuất policy/version
cohort mới, dự kiến thời gian, ngân sách cùng phần đang vướng. Giữ complete
user history, không chọn theo model quality/label thuận lợi; bàn giao Silver
thật kèm selection/manifest/config/checksum/profile và cold/excluded counts.
Mình sẽ chạy lại EDA/preparation và comparison chính thức sau khi input và
generation path đã được kiểm chứng. Chi tiết và artifacts ở gói review đính
kèm; nhờ xác nhận nhận được và phản hồi các quyết định trên.

## Tin nhắn gửi M3

M3 ơi, mình gửi EDA và preparation thực tế của H02 v3 để review subset,
evaluation population và phạm vi metrics trước comparison chính thức.

M2 đã kiểm tra độc lập input/manifests/lineage và đọc lại 5 bảng preparation
PASS. Dữ liệu có 8.412 events, 567 users, 45 ngày; category unknown chiếm
37,16%, 6 users hoạt động nhất chiếm 17,74% events. Preparation có 410 train
users, 2.380 candidate items; 25 raw label users nhưng chỉ 11 evaluation users
với 15 eligible purchase pairs, 14 label users bị loại theo protocol.

Mình đề xuất chưa chốt v3 làm cohort cho kết quả comparison chính. Nhờ M3
review coverage/skew/cold exclusions và cùng M1/M2 chốt tiêu chí cohort lớn
hơn; 100–200 eligible users chỉ là mục tiêu ban đầu để bàn, chưa phải ngưỡng
thống kê bảo đảm. Chưa có model fit, predictions, comparison metrics hay F05.

M2 sẽ phụ trách generation chỉ cho toàn bộ frozen evaluation users, giữ toàn
bộ training data và catalog, kèm guards/validators/tests; hiện đây vẫn là đề
xuất chưa implement. Nhờ M3 review hai model cùng users/labels/K/catalog/seen
policy, missing predictions vẫn góp zero và coverage@10 ghi rõ user scope,
không so lẫn với coverage all-train của run cũ. Review này không đòi M3 viết
lại evaluator hoặc analytics/serving runner.

Gói đính kèm có report, 5 figures, JSON/CSV aggregates, preparation tables,
receipts/checksums và read-back evidence. Có thể dùng cho data/methods và
limitations; model-results table chờ H03 từ cohort đã chốt. Nhờ xác nhận nhận
được và phản hồi coverage, tiêu chí population cùng các điểm cần M1/M2 làm rõ.
