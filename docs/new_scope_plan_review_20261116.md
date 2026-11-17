# Review bộ plan `new 3mems` — 16/11/2026

## Kết luận

**Scope hợp lý và phù hợp yêu cầu giảng viên đã cung cấp; có thể dùng bản
Combined làm kế hoạch điều phối. Bộ tài liệu còn lỗi đường dẫn và chưa mô tả
đủ rõ base tích hợp của M1/M2 để thực thi trên checkout M2 này.** Không cần
viết lại toàn bộ plan hoặc đưa cloud/serving vào scope.

Đã đọc cả sáu tài liệu trong `new 3mems`, đối chiếu code/config local, fetch
remote refs và kiểm tra code/evidence mới trên `origin/main`. Lượt này chỉ
review và thêm tài liệu; không pull/merge, sửa sáu plan gốc, commit/push, quét
raw CSV, train model hoặc mở final-test stage.

## 1. Snapshot dùng để review

| Đối tượng | Snapshot ngày 16/11/2026 |
|---|---|
| Local M2 | `m2/m02-evaluation-contract`, HEAD `30af35dc78b3938ff091147663b5292fdeb23a16`, có thay đổi chưa commit |
| Remote main sau fetch | `e88c767bd3a14990c6d91b0e22b513592e442320` |
| M1 cohort branch | `origin/m1/phase4-real-cohort`, `af3f1aa809deca8e737f28150d04d9cce985fda7`, đã vào remote main |
| Remote M2 | `6edb4b6d760707b96fc5dfd623f8458ffe0d7470`; chưa chứa toàn bộ local M2 |
| Local HEAD so với remote main | 12 commits chỉ có ở HEAD, 3 commits chỉ có ở remote main; không thể fast-forward trực tiếp |

Ba commits mới của main là `37a08ae`, `af3f1aa`, `e88c767`. Có sampler
`--mode cohort`, `configs/cohort.yaml`, cohort tests, Phase 4 docs/evidence và
thay đổi Silver/runner. Local M2 chưa có các thay đổi này. Remote main chưa có
module `src/models` của M2; local M2 đã có preparation, ALS, popularity,
evaluator, export và adapter.

Các số liệu cohort mới trong review là **evidence do M1 công bố trong Git**,
không phải số đếm từ Parquet được reviewer chạy lại. Cohort/Silver artifacts
ở các paths của evidence chưa có trên máy M2 này. Pull code không tải những
artifacts bị Git ignore.

## 2. Những quyết định đúng nên giữ

| Quyết định | Đánh giá |
|---|---|
| Một bài toán recommendation, ALS so với popularity | Tận dụng implementation đã có, có so sánh phương pháp và phân tích |
| Docker/PySpark local, subset có giải thích | Phù hợp hướng dẫn giảng viên; không cần public cloud hoặc toàn bộ nguồn |
| Giữ data quality, temporal semantics, cùng evaluation population | Là điều kiện correctness, không nên cắt để tiết kiệm thời gian |
| Không bắt ALS thắng | Đúng; chất lượng thực nghiệm nằm ở thiết kế và phân tích trung thực |
| Development chronological holdout; không mở final-test stage mới | Phù hợp code hiện có và tránh thêm workflow chưa hoàn thành |
| E2 tùy chọn, tối đa 4 giờ công sau F01–F04 | Hợp lý hơn việc buộc benchmark thành đường găng; requirement không bắt mọi hướng thí nghiệm |
| Không bắt wrapper một lệnh hoặc serving backend | Chuỗi CLI có thể tái lập đáp ứng mục tiêu mà không cần refactor orchestration |
| Independent rerun, read-back và tolerance khai báo trước | Đủ kiểm tính tái lập, không yêu cầu Parquet/model bytes giống nhau sau refit |
| Mỗi owner viết phần report của mình, M3 tổng hợp | Giảm tải M3 và giữ trách nhiệm giải thích kết quả |
| Kỹ thuật 16–22/11, report/slides chốt 26/11, rehearsal 27–28/11 | Đúng mô hình bảy ngày kỹ thuật rồi hoàn thiện bản nộp |

README đã quy định Combined là base, plan tổng cũ chỉ tham chiếu. Vì vậy
NDCG/final-test flow/lịch 22–24/11 trong bản cũ không phải yêu cầu đang áp
dụng. Nên thêm banner tham chiếu ngay đầu bản cũ để người mở trực tiếp không
dùng nhầm, nhưng không cần viết lại lịch sử của nó.

## 3. Findings và điều chỉnh cần thiết

### R01 — P1: xác định base tích hợp trước H01/H02

Combined dòng 71–79 và M1 plan dòng 20 nói sampler đã có: **đúng trên remote
main mới**. Tuy nhiên local M2 hiện chỉ nhận `--mode etl|ml`. Bỏ qua bước tích
hợp sẽ làm lệnh cohort/config mới không tồn tại trên checkout đang chạy.

Đưa nội dung này vào M1-01/M2-01 hiện có: ghi M1 source ref, M2 source ref hoặc
source package, base tích hợp và working directory. Tích hợp có kiểm soát,
bảo toàn local changes; không dùng `pull --ff-only` như thể hai nhánh chưa
phân kỳ. Chạy checks phù hợp khi thực sự tích hợp code/shared config.

Không giao M1 viết lại sampler. Đây là dependency tích hợp, không phải thiếu
implementation sampler trên remote.

### R02 — P1: 24 liên kết hỏng; repository check đang FAIL

Trong sáu plan, kiểm tra 36 local Markdown links: **24 không resolve**. Các
link `../bigdata_project/...` trỏ đến folder không tồn tại ở repo này.

Ví dụ: từ `new 3mems`, root thực là `..`; đường dẫn đúng tới code hiện hữu là
`../src/...`, tới tài liệu là `../docs/...`, không có tầng `bigdata_project`.
Với cohort/Phase 4 files, còn cần tích hợp code/docs mới hoặc dẫn tới đúng
remote version trước khi local links tồn tại.

Các vị trí gồm Combined dòng 77; M1 dòng 18–34; M2 dòng 18–19; M3 dòng 20–21;
README dòng 59; và bốn links trong plan tham chiếu dòng 93–96. Những câu yêu
cầu chạy từ folder `bigdata_project` cũng phải đổi thành repository root thực.
Nguồn `D:\tranh\Download\...` ở Combined dòng 15 có thể dẫn tới bản proposal
đang có trong `docs/` để người khác kiểm tra được.

`scripts/verify.ps1 -Scope repo` trả exit code **1**, đúng vì các links này.
Đây là lỗi tài liệu quan sát được, không phải lỗi Spark/model.

### R03 — P2: mô tả checkout ML đang dùng ngữ cảnh của M1

M2 plan dòng 23 ghi checkout không có đầy đủ ML modules. Mô tả này phù hợp
remote main/M1 integration checkout, **không phù hợp local M2 hiện tại**.

Nên viết rõ: main chưa tích hợp ML; nhánh M2 đã có ML và block scorer local;
H01 bàn giao exact version/config/commands để tích hợp. Không biến H01 thành
task viết lại preparation hoặc ALS. HEAD SHA một mình chưa nhận diện các
thay đổi chưa commit: cần source package/checksum hoặc commit được phép tạo.

Package ML local hiện có tại
`artifacts/ml-block-scoring-20261116/attempt-01/source-package/project.zip`,
SHA-256 `c20fbb4d7250542de0be5a3f852922bc3b54ae5f5c7faddd4f6c9b0b5450a585`.
Nó nhận diện snapshot ML đã đóng gói, không tự là snapshot tích hợp mới nhất
của cả M1/M2. Người nhận vẫn cần kiểm các commands thực dùng.

### R04 — P1 execution dependency: nhận dữ liệu, không chỉ fetch code

Evidence M1 trên remote main ghi:

| Chỉ số | Giá trị |
|---|---:|
| Selected/Silver events | 454 / 454 |
| Selected users / ngày có events | 46 / 41 |
| Train / holdout events | 372 / 82 |
| Train users / items / interactions | 32 / 229 / 236 |
| Eligible evaluation users | 1 |
| All-train scoring pairs | 32 × 229 = 7.328 |
| Model trained | false |
| Source selection duration | Khoảng 1.957 giây, gần 33 phút |

Counts và workload nhất quán trong evidence; 1 user là smoke, chưa phải
quality cohort. Nhận định này trong Combined và member plans là đúng.

H02 cần giao cohort/Silver thực kèm manifest/config hoặc commands tạo lại.
Trên máy này hai raw CSV hiện nằm ngay repo root (`2019-Oct.csv`,
`2019-Nov.csv`), không nằm trong `data/raw/` như paths trên máy M1. Tổng size
metadata là 14.675.375.250 bytes; không hash/đọc nội dung source trong review.
Commands/mounts phải dùng paths thực. Không cần di chuyển hoặc ghi đè raw.

Trước khi tạo cohort lớn hơn, M1/M2 chốt target evaluation counts/coverage và
resource budgets. Hàng chục/hàng trăm users là mục tiêu thực dụng có giải
thích, không tự là ngưỡng thống kê hoặc requirement môn học. `>0` chỉ là guard
chạy được; không đủ một mình để nghiệm thu F01/F03 về chất lượng thực nghiệm.

### R05 — P2: chốt metrics đang có, không mở lựa chọn implementation mới

Combined cho MAP hoặc NDCG có điều kiện là hợp lý, nhưng code hiện tại đã chốt:

- K = 10; weights view/cart/purchase/remove = 1/3/5/0.
- Weighted popularity = tổng positive train preference.
- MAP@10, Recall@10 và catalog coverage@10.
- Protocol validator yêu cầu đúng ba metric IDs này; NDCG chưa có trong path.

H01 nên chốt **MAP@10 và Recall@10 làm bảng chính**, dùng coverage đã tính sẵn
nếu hữu ích. Giữ nguyên output/protocol hiện có; không xóa coverage khỏi
config chỉ vì scope tối thiểu cho phép hai metrics, không viết NDCG mới.

Nguồn: [protocol](../configs/evaluation_protocol.yaml),
[protocol validator](../src/models/protocol.py),
[evaluator](../src/models/ranking.py).

### R06 — P2: cụ thể hóa CLI bỏ serving và ý nghĩa timing

`models.run_ml` hiện luôn chạy preparation → comparison → serving export,
và outer validator yêu cầu cả ba child receipts. Vì vậy không thể dùng adapter
này rồi coi serving đã tự biến mất theo plan.

Đường nhỏ nhất cho scope mới là gọi hai CLI đã có:
`models.prepare_training_data` → `models.run_als`. `run_als` đã fit cả ALS lẫn
popularity, evaluate và ghi predictions/metrics/model. H01/H04 cung cấp đầy
đủ arguments, paths và read-back commands theo runtime thực dùng. Không cần
sửa adapter/runner chỉ để baseline được chạy.

`run_als.duration_seconds` hiện đo toàn comparison stage, gồm hai phương pháp,
validation và ghi/đọc outputs. Không gán duration này riêng cho ALS hoặc cho
popularity. Nếu chưa có substage timers, báo comparison-stage wall time với
phạm vi rõ ràng; nếu cần tách timing thì bổ sung nhỏ, giữ riêng fit/scoring/
evaluation/I/O và không coi một run là kết luận tốc độ tổng quát.

Nguồn: [comparison CLI](../src/models/run_als.py),
[outer adapter](../src/models/run_ml.py).

### R07 — điều kiện khả thi: cohort/workload và availability phải đo thật

Giờ công cộng đúng: M1 32h + M2 36h + M3 34h = 102h; phần kỹ thuật 60h.
Giả định 3 × 4h × 7 ngày = 84h, dư 24h trước phần viết song song. Plan đã
ghi đúng đây là estimate và phần viết dùng một phần buffer; không có lỗi
phép tính hoặc bảo đảm availability ngầm.

Rủi ro lớn nhất vẫn là cohort đủ để phân tích nhưng nằm trong 100k interactions
và 1M scoring pairs. Block scorer giới hạn bảng trung gian, không bỏ total
work cap. Nếu all-train generation chặn, comparison-only change phải gồm
caller/config, guards/counts và validators/tests; không chỉ sửa một biến
users. Giữ mọi frozen evaluation user và positive-train catalog. Quyết định
làm thay đổi này dựa trên preflight trước quality metrics.

Mốc baseline chính thức 18/11 khả thi có điều kiện: H01 tới sớm và H02 có
data thực, không chỉ reference. Nếu trễ, dùng nhánh xử lý blocker trong
Combined; bỏ E2/demo phụ, giữ fairness/correctness và thời gian rerun.

## 4. Thứ tự phù hợp cho M2

1. Hoàn thiện H01 từ implementation hiện có: exact snapshot, config graph,
   direct CLIs, K/weights/metrics, workload formula và validators/read-back.
2. Cùng M1 xác định base tích hợp mới; nhận cohort smoke/Silver thật và xác
   minh manifest/config/bytes. Không cần chờ M3 analytics/serving.
3. Chạy smoke bằng CLI trực tiếp để bắt lỗi fit/evaluate; ghi rõ 1-user smoke.
4. M1 tăng cohort theo policy đã khai báo; M2 preflight eligibility/workload,
   quyết định comparison-only nếu cần rồi mới chạy quality comparison.
5. Freeze 19/11, H03/H04 19–20/11, M3 rerun 21/11 và đóng kỹ thuật 22/11.

Không cần thay đổi kiến trúc project hoặc viết lại ba member plans. Cần sửa
paths/ngữ cảnh checkout, ghi base tích hợp và cụ thể hóa H01/H02 theo các
đầu việc đã có. Giữ Combined làm authority cho công việc còn lại, đưa quyết
định được team dùng vào config/decision log theo quy ước repository.

## 5. Kiểm chứng và giới hạn của review

- Đọc sáu Markdown files; đối chiếu precedence, F/T/H IDs, ownership và lịch.
- `git fetch --all --prune`: thành công; đối chiếu refs/ancestry/code/evidence.
- Audit 36 local links của sáu plan: 24 links hỏng.
- `verify.ps1 -Scope repo`: FAIL, exit 1 do links của bộ plan được thêm vào.
- Xác nhận code/config ML local, cohort code/tests trên remote main và
  checksum package ML hiện có; không chạy lại tests remote hoặc model.
- Không có cohort/Silver mới ở các paths M1 ghi trên máy này, nên chưa xác
  minh trực tiếp Parquet/counts, chất lượng model hoặc khả năng tái lập F05.
- Review này bổ sung tài liệu và mục lục; giữ nguyên sáu plan và code có sẵn.

## 6. Cập nhật checkpoint theo yêu cầu người dùng

Sau review, người dùng yêu cầu commit công việc đã hoàn thành và Git-ignore
folder `new 3mems/`. Folder plan được giữ nguyên local; rule `/new 3mems/`
được thêm vào `.gitignore`. Kết quả 24 links hỏng ở trên là snapshot trước
thay đổi này. Repository checker bỏ qua Markdown trong folder đã ignore;
điều đó không sửa các links hoặc xác nhận bộ plan local đã qua validation.
Các quyết định/config/commands cần chia sẻ cho H01 vẫn phải nằm trong tài
liệu hoặc artifacts bàn giao người nhận truy cập được.
