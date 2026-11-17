# Đề xuất scope kỹ thuật 7 ngày — 16/11/2026

Trạng thái: **đề xuất để team chốt**, dựa trên hướng dẫn môn học người dùng
cung cấp trong cuộc trao đổi ngày 16/11. Không thay thế plan sáu tuần hoặc
đánh dấu các Must cũ đã hoàn thành. Phạm vi 7 ngày gồm code, dữ liệu, thực
nghiệm và evidence; chưa tính viết report/slides chính thức.

## 1. Quyết định đề xuất

Giữ một bài toán: **Batch Product Recommendation with PySpark: ALS vs
Popularity and Local Processing Experiments**.

```text
E-commerce CSV -> deterministic user cohort -> validated Silver Parquet
              -> temporal ML preparation -> fixed ALS + popularity
              -> identical-population ranking metrics + local result files
```

Chạy bằng Docker/PySpark local trên một máy. Không cần public cloud,
BigQuery, Firestore, RFM/funnel hoặc web application để chứng minh bài toán.
Không đổi dataset hoặc thuật toán chính: tận dụng code đã có và tập trung
vào real-data integration, evaluation và một thí nghiệm hệ thống nhỏ.

Hướng dẫn môn học được cung cấp cho phép subset đa dạng có giải thích,
local VM/Docker, thuật toán sẵn có và một tập thí nghiệm phù hợp. Cam kết
cloud/full-data/analytics/serving trong plan sáu tuần là scope do project tự
đặt; không còn là điều kiện cần theo hướng dẫn này. Team cần ghi nhận thay
đổi scope và đồng bộ proposal/tài liệu bàn giao trước khi dùng scope mới.

## 2. Giữ / bỏ / giới hạn

| Hạng mục | Scope 7 ngày | Lý do |
|---|---|---|
| Dataset e-commerce hiện có | Giữ | Đã có schema, parser, fixtures, protocol và raw files |
| Toàn bộ hai tháng/full-source training | Bỏ cam kết | Chọn cohort trong development window, giữ history đúng scope |
| Mốc ~1M events | Bỏ quota | Chọn workload vừa tài nguyên và đủ điều kiện đánh giá |
| Docker/Spark runtime | Giữ bản pin hiện tại | Tránh đổi runtime hoặc dựng cluster mới |
| CSV validation/quarantine/dedup/Silver | Giữ | Đây là evidence về data engineering/veracity |
| ALS + weighted popularity | Giữ hai cấu hình cố định | Có so sánh phương pháp thật, không chỉ chạy một model |
| Tuning grid, thêm model, reranking | Bỏ | Không phục vụ mục tiêu tối thiểu trong 7 ngày |
| RFM/funnel và analytics runner M3 | Bỏ khỏi luồng bắt buộc | Có correctness/integration gaps và là bài toán thứ hai |
| GCS/Dataproc/IAM/Billing export/cost SQL | Bỏ | Cloud không bắt buộc, hiện thiếu nhiều gates |
| BigQuery/Firestore/emulator/version activation | Bỏ | Không cần backend serving cho offline recommendation experiment |
| Raw-ID serving export/served-user contract | Optional, dùng lại nếu không tốn việc | Không còn là prerequisite cho đánh giá hoặc demo |
| Final-test/refit/release stage mới | Hoãn | Dùng development holdout đã có, trình bày đúng loại evidence |
| Experiment hệ thống | Giữ một biến: local threads 1 vs 2 | Đủ phân tích tài nguyên mà không cần multi-node |
| Reproducibility, counts, leakage, baseline fairness | Giữ | Không đánh đổi correctness để giảm scope |

Giữ code cloud/analytics/serving trong repository như phần đã phát triển,
ghi rõ excluded/future work; không tốn thời gian xóa hoặc sửa hết module
không dùng. Không lấy output RFM/funnel hiện còn lỗi làm kết quả thực nghiệm.

## 3. Dataset và tính đại diện

`silver-handoff` hiện tại là 20k prefix sample, chỉ có 01/10 và 01/11, zero
eligible evaluation users. Dùng để kiểm tra schema/bytes, không dùng làm
evidence chất lượng recommendation. [Readiness](ml/silver_readiness.md).

M1 cần tạo cohort thật bằng stable hash user ID (hoặc stratification dựa trên
train-only attributes được ghi rõ), độc lập với kết quả holdout/final-test.
Giữ mọi event của selected users trong scope đã tuyên bố; không cắt prefix,
không cắt mỗi user vài events để đạt một số tròn.

Tái sử dụng development windows hiện có để giảm code phải viết:

- Train: `[2019-10-01, 2019-11-01)` UTC.
- Evaluation holdout: `[2019-11-01, 2019-11-15)` UTC.
- Dữ liệu từ 15/11 trở đi nằm ngoài scope kỹ thuật 7 ngày; không mở real
  final-test stage hoặc đổi access guard để chạy cho tiện.

Không ấn định cohort theo số events trước khi đo. Chốt ba budget hiện có:
positive train interactions <=100.000, requested scoring pairs <=1.000.000,
RAM/duration phù hợp máy thật. Mục tiêu có hàng chục đến hàng trăm eligible
evaluation users là mục tiêu engineering sơ bộ, không phải bảo đảm statistical
power. Báo counts thực; zero users là failure. Nếu population quá ít, sửa
sampling/scope trước freeze; không lọc users theo model success/quality.

M1/M3 lưu profile của subset và nguồn/mẫu tham chiếu đủ rộng: date coverage,
event-type proportions, category coverage/top categories, null/error rates,
train/holdout users/items, cold rates và activity distribution. Giải thích
nhóm nào thiếu/overrepresented; chỉ dùng hash không tự chứng minh đại diện.
Sampling không được thiết kế dựa trên việc ALS có thắng popularity hay không.

Tạo complete history có thể vẫn cần một lượt đọc source CSV trong declared
window. Hai raw files hiện khoảng 14,68 GB theo metadata; không đồng nghĩa
pipeline sẽ xử lý/train toàn bộ 14,68 GB. Phân biệt `source_records_scanned`,
`selected_raw_events` và `silver_events`. Đo bước sampling riêng, không coi
source scan là miễn phí hoặc khẳng định full-source quality từ cohort.
Lượt nghiên cứu này không đọc/scan/hash full raw files.

## 4. Thay đổi code tối thiểu

| Việc | Tái sử dụng | Phần còn phải làm |
|---|---|---|
| Raw cohort thật | `src/ingestion/build_samples.py`, CSV-aware parser | Existing ML sampler chọn từ Silver đã có; prefix Silver không phục hồi history. Cần cohort từ source phù hợp hoặc accepted non-prefix Silver |
| Data engineering | `processing.bronze_to_silver`, validators/manifests | Chạy trên cohort thật, read-back và ghi đúng scope/provenance |
| Comparison-only ML | `prepare_training_data`, `run_als`, popularity/evaluator | Cho comparison generate toàn bộ frozen evaluation users, không mặc định mọi train user; cập nhật guard/counts/validator và tests tương ứng |
| One-command local run | Các stage CLI và immutable outputs hiện có | Thin wrapper gọi Silver -> preparation -> ALS/popularity; bỏ dependency analytics/serving, không chèn fixture stage để giả end-to-end |
| Performance experiment | Logging/RSS/event-log helpers đã có | Harness cho cùng real dataset, local[1]/local[2], repeated measurements |
| Demo | Saved predictions, mappings và model | In/read-back vài raw-ID lists nếu cần; backend lookup service không bắt buộc |

Comparison-only workflow nên có config riêng, ví dụ `als_reduced.yaml`, giữ
nguyên hyperparameters. Default/historical workflow vẫn được bảo toàn.
Scorer nhận được arbitrary requested-users DataFrame; phần hiện cản là
`run_als.py` đang hard-code all train users và validator yêu cầu generated
count bằng train count. Đây là thay đổi caller/receipt có thể kiểm chứng,
không cần viết scorer mới hoặc âm thầm giảm catalog.

Candidate catalog giữ mọi positive-train item; mọi frozen evaluation user có
prediction attempt. Ví dụ: 5.000 train users, 10.000 items và 100 evaluation
users cần 50M pairs nếu score all train users, nhưng chỉ 1M pairs cho đúng
evaluation population. Đây là ví dụ workload, không phải counts đã đo.
Nếu `U_eval × I` vẫn vượt cap, giảm cohort trước freeze; không bỏ users khó
hoặc cắt candidates sau khi xem metrics.

Không tiếp tục task served-user scope/Firestore retry trong phương án này.
Nếu cohort nhỏ đã fit cả all-train scoring budget, có thể giữ `run_als` hiện
tại để có baseline sớm, rồi chỉ làm comparison-only change khi thực sự cần.
Không để refactor scope trở thành lý do trì hoãn run thật.

## 5. Thực nghiệm tối thiểu

### E1 — Chất lượng: ALS vs popularity

Một cohort/version, cùng train/holdout, candidates, K=10, repeat policy,
labels và frozen evaluation users. Parameters/weights cố định trước khi xem
real quality metrics; không grid search. Ghi MAP@10, Recall@10 và catalog
coverage; giữ missing lists với zero contribution và báo cold exclusions.
ALS không bắt buộc thắng popularity; kết quả không thắng vẫn giải thích được.

Kết quả ghi đúng tên **development chronological holdout evaluation**, không
gọi là untouched final-test result. Không xây final-release path trong 7 ngày.
Nếu dùng holdout để điều chỉnh bất kỳ design/parameter nào, disclosure việc
đó; không tuyên bố có independent final-test evidence. Giữ sealed window và
access policy hiện tại, không sửa checksum/access flag để lách guard.

### E2 — Hệ thống: một biến tài nguyên

Cùng cohort/code/partition settings/memory/scorer, so local[1] và local[2]
ở ETL+preparation hoặc một stage cố định đã chọn trước measurement. Ít nhất
3 timed runs mỗi cấu hình; mỗi run mở JVM/container riêng và dùng cùng một
warm-up recipe. Chạy serial, đổi/cân bằng thứ tự và kiểm soát cold/warm-cache
policy. Ghi median
và min–max, wall time, JVM/process memory, task count, shuffle/spill; metric
không đo được ghi unavailable. Không chọn model theo các runs này.

`local[K]` là K worker threads trên một máy, không phải K worker nodes.
Override environment bên trong Compose container, log `SparkContext.master`
thực và CPU/RAM limit; không chỉ đổi biến host trong khi Compose vẫn pin
`local[2]`. Không đổi cả dataset, threads và RAM trong cùng phép so sánh.

Nếu dữ liệu nhỏ chạy chậm hơn khi tăng threads, phân tích overhead/partition
bottleneck; không giấu kết quả. Không suy ra multi-node scalability từ local
thread experiment. Benchmark scorer synthetic hiện có chỉ là supporting
evidence; nó chưa chứng minh tổng RSS thấp hơn hoặc pilot readiness.

Không thêm dataset-size sweep, nhiều CPU/RAM combinations hoặc storage-format
comparison vào đường bắt buộc. Những hướng đó là phần mở rộng nếu đã hoàn tất.

## 6. Lịch 7 ngày và ownership

Giả định chưa được xác nhận: ba người, mỗi người khoảng 4 giờ tập trung/ngày,
tổng 84 person-hours. Dự trù mới khoảng M1 20h, M2 22h, M3 18h (60h), còn 24h
buffer cho integration/lỗi. Đây là estimate mới từ tasks còn thiếu, không
phải lấy planned hours sáu tuần nhân với phần trăm progress. Nếu availability
thấp hơn giả định, phải lập lại lịch, không bảo đảm hoàn thành bằng lịch này.

| Ngày | M1 | M2 | M3 | Exit gate cuối ngày |
|---|---|---|---|---|
| D1 | Chốt source/cohort policy, sampling/profiling và thử extraction | Freeze phương pháp/params; chuẩn bị comparison-only config/tests nếu cần | Chốt evidence schema, kiểm diversity/protocol, dựng experiment harness | Scope và experiment matrix chốt; có candidate cohort/ETA cụ thể cho real Silver |
| D2 | Silver thật + manifests/read-back, sửa producer defects | Readiness và một real ALS/popularity comparison | Independently kiểm counts/metrics/population | Có eligible users và real baseline metrics; chưa cần đẹp hoặc ALS thắng |
| D3 | Nối thin local wrapper, input/output namespaces | Chốt comparison receipt, missing/cold correctness | Chạy độc lập đường thật; small raw-ID demo nếu rẻ | Một run thật đi từ cohort đến metrics, không fixture business stage |
| D4 | Freeze sampling/ETL/config và runtime | Freeze chất lượng sau bug fixes, chạy evaluation đã khai báo | Kiểm nguồn số liệu, bảng chất lượng và input identities | Green frozen technical version; không thêm feature/model |
| D5 | Cùng M3 vận hành các runs tài nguyên | Kiểm tính tương đương và giữ model protocol | Chạy E2, aggregate median/spread và tạo figures | Hai bảng/figures chất lượng + hiệu năng truy về logs |
| D6 | Fix owned integration defects | Fix owned ML defects, rerun phần bị ảnh hưởng | Clean-clone run trên máy/thư mục độc lập | Người khác tái lập được bằng hướng dẫn; còn buffer sửa lỗi |
| D7 | Chốt package/data inventory | Chốt model/metrics/mappings | Chốt evidence index, technical demo và archive | Code/input/outputs/configs/evidence đồng nhất, checklist pass |

M3 chuyển trọng tâm sang experiment/evidence/integration, không tiếp tục
BigQuery/Firestore/RFM. M1 không sửa thay ML; M2 không gánh cloud/analytics.
Report/slides/presentation tiếng Anh vẫn là yêu cầu môn học, làm sau khoảng
7 ngày kỹ thuật này; evidence/figure labels chuẩn bị bằng tiếng Anh từ đầu.

## 7. Điều kiện dừng và định nghĩa hoàn thành

- D2 chưa có evaluation users: toàn team ưu tiên input/sampling; dừng demo,
  analytics, tuning và refactor không phục vụ baseline. Không dùng sample 20k
  hiện tại để bịa accuracy hoặc gỡ guard zero-users.
- Run vượt budget/OOM: giảm declared cohort trước freeze, giữ histories và
  sampling độc lập nhãn; không chỉ tăng caps hoặc đổi windows theo quality.
- D3 chưa có end-to-end thật: chỉ sửa data/ML integration. Không chuyển sang
  dựng cloud hoặc đổi dataset để cứu tiến độ.
- Sau D4: feature freeze; chỉ bug fixes có version/disclosure và regression.
- Không có deployment backend là outcome đúng của scope mới, không phải
  một Firestore gate đã được hoàn thành.

Done kỹ thuật khi đủ: cohort/profile/provenance; Silver reconciliation;
real ALS+popularity comparison công bằng; E2 có measurements lặp lại;
model/metrics/data identities; one-command reproduction; independent rerun;
limitations và các output đã hứa có thể đọc lại. Source dataset lớn không
thay cho việc chứng minh scope thực tế đã chạy.

## 8. Cách giải thích đồ án và giới hạn

Volume: nguồn hai CSV khoảng 14,68 GB; báo riêng selected/processed bytes và
events. Veracity: validation, quarantine, dedup và temporal leakage controls.
Value: offline future-purchase ranking; không tuyên bố conversion/revenue lift.
Variety: nhiều hành vi/categories/time/numeric fields nhưng chủ yếu một schema
tabular; không phóng đại format diversity. Velocity: dữ liệu lịch sử batch,
không phải hệ thống streaming. Theo hướng dẫn đã cung cấp, không cần đủ 5V.

Thông điệp bảo vệ: nhóm chọn subset đa dạng, có provenance và temporal history
để so sánh hai phương pháp; dùng Spark local để thực nghiệm xử lý dữ liệu;
phân tích tradeoffs chất lượng/tài nguyên và giới hạn, không tuyên bố train
full source, cloud deployment hoặc distributed cluster đã được triển khai.

Không dùng 21% của plan sáu tuần làm tiến độ scope mới. Sau khi team chốt,
tạo checklist/version scope mới và cập nhật proposal/owner plan tương ứng;
giữ progress report cũ như snapshot theo scope tại thời điểm audit.

## 9. Căn cứ nghiên cứu

- Hướng dẫn môn học người dùng cung cấp ngày 16/11/2026: subset được giải thích,
  local environment được chấp nhận, không cần SOTA/toàn bộ nguồn/cloud trả phí.
- [ALS và implicit feedback — Spark 3.5.3](https://dlcdn.apache.org/spark/docs/3.5.3/ml-collaborative-filtering.html): giữ thuật toán có sẵn phù hợp implicit events.
- [Local master URLs — Spark 3.5.x](https://spark.apache.org/docs/3.5.6/submitting-applications.html#master-urls): phân biệt threads local và cluster nodes.
- [Monitoring/event logs — Spark 3.5.x](https://spark.apache.org/docs/3.5.6/monitoring.html): thu task/runtime evidence. Runtime project vẫn giữ 3.5.3.
- [Readiness thật](ml/silver_readiness.md), [block scorer và số đo](ml/block_scoring.md), [progress hiện tại](progress_report_20261116.md): code local đã có, gates input/cloud/analytics còn thiếu.
