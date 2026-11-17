# Progress report — 16/11/2026

**Project khoảng 21%; M1 khoảng 26%, M2 khoảng 28%, M3 khoảng 7%**, tính theo
toàn bộ Must scope của kế hoạch sáu tuần. Đây là ước lượng từ evidence có thể
kiểm tra, không phải tỷ lệ số dòng code, số tests hoặc đánh giá năng suất thành viên.
Phần code local đã đi xa hơn các tỷ lệ này; các gate cloud, dữ liệu đúng scope,
nghiệm thu và deliverables cuối kỳ còn thiếu evidence.

**Người đọc chính là M2. Base tiếp tục làm việc là checkout
`m2/m02-evaluation-contract` hiện tại**, chứa toàn bộ `origin/main` cùng code
ML/consumer mới hơn remote M2, readiness và block scorer chưa commit. Remote tip mới nhất
theo thời gian là M3 runner, nhưng không thay thế checkout M2 (chi tiết mục 2).

**M2 có thể tiếp tục độc lập.** Block scorer đã được triển khai/kiểm chứng
synthetic local (mục 9); task kế tiếp là tách evaluation/generation/served scope.
Baseline thật đang bị chặn bởi sample không có eligible evaluation users;
nghiệm thu serving và cloud cần M1/M3 cùng các quyết định của team.

Audit bổ sung xác nhận hai lỗi analytics còn tồn tại: funnel bỏ nhóm không có
view, và fixture/expected gộp sai purchase sessions. Vì vậy điểm M3 ở M02/M04
được điều chỉnh xuống mức chuẩn bị một phần; các tỷ lệ là estimate của report,
chưa phải đánh giá đã được owners phê duyệt.

## 1. Phạm vi và cách đánh giá

Ngày đối chiếu: **2026-11-16, Asia/Bangkok**, fetch lại trong lượt audit bổ sung
(mốc ghi nhận refs **13:04 +07**). Đã `git fetch origin --prune`
thành công, liệt kê toàn bộ 3 local branches và 11 remote branches của `origin`,
so ancestry/diff, đọc code/config/tests và evidence đang có trên máy.
Không checkout/merge/pull nhánh khác trong lượt lập báo cáo.
Inventory ghi đủ 14 branch refs, tip SHA, author/committer date, merge-base,
commit riêng và net changed files tại
`artifacts/progress-audit-20261116/attempt-01/branches.json` (local, ignored).

Sáu tài liệu đầu vào local:

- `End_to_End_Project_Plan.md`: Must M01–M12, phạm vi và trọng số công việc.
- `Feedback_Use_With_Plan.md`: các điểm cần sửa về packaging, serving retry,
  stage reuse, final-test timing và đếm CSV lỗi cấu trúc.
- `MEMBER_1_PLATFORM_DATA.md`, `MEMBER_2_ML.md`,
  `MEMBER_3_ANALYTICS_SERVING_REPORT.md`: nhiệm vụ và acceptance từng owner.
- `TEAM_COOPERATION_PLAN.md`: T01–T17, dependency và quy tắc bàn giao.

Các plan local đang ngoài Git; báo cáo này ghi lại yêu cầu cần thiết để người
review không phải có các file đó mới hiểu kết luận. Config/contracts versioned
là nguồn xác định hành vi hiện tại; checklist chưa tick trong plan không tự nó
chứng minh một task chưa được làm.

Codebase được đánh giá tại branch `m2/m02-evaluation-contract`, HEAD
`30af35dc78b3938ff091147663b5292fdeb23a16`, **cộng thay đổi readiness chưa commit**.
Phần bổ sung task scorer tại mục 9 có source/config identities riêng; không
coi HEAD hay receipts trước task là identity của code scorer mới.
Nhánh M3 có phần chưa merge được đọc trực tiếp bằng `git show`; không được coi
là đã tích hợp hoặc nằm trong bộ 301 tests của checkout M2.

Giới hạn: đây là audit repository, branch tips và local evidence, không kiểm kê
tài khoản GCP hay công việc chưa được chia sẻ trên máy khác. “Chưa có evidence”
không khẳng định thành viên chưa làm việc đó ở nơi khác. Branch protection,
IAM, Billing và remote CI chưa được xác minh từ hệ thống quản trị trong lượt này.

### Công thức phần trăm

Dùng planned hours M01–M12 trong root plan làm **trọng số**, không phải giờ đã
làm thực tế: M1 **119**, M2 **66**, M3 **79**, tổng **264**. Mỗi phần việc của
một owner được chấm theo mức evidence:

| Điểm | Ý nghĩa |
|---:|---|
| 0% | Chưa có deliverable/evidence đủ để ghi nhận milestone này |
| 25% | Có một phần code, draft hoặc chuẩn bị cụ thể; phần chính còn thiếu |
| 50% | Luồng chính đã có code/fixture verification phù hợp contract trong scope đã nêu; còn thiếu tích hợp hoặc gate quan trọng |
| 75% | Phần owner gần đủ; còn bước review/kiểm chứng bắt buộc được nêu rõ |
| 100% | Đủ acceptance của phần owner, có evidence và review tương ứng |

`progress(owner) = sum(planned_hours × evidence_fraction) / sum(planned_hours)`.
Project dùng tổng trọng số của cả ba người, không lấy trung bình ba tỷ lệ.
Điểm partial là judgment có thể điều chỉnh khi owners bổ sung evidence;
không nên đọc chênh lệch vài điểm phần trăm như một phép đo chính xác.
Không cộng điểm Should/Could để bù cho Must còn thiếu.
Root plan quy định trọng số và acceptance; thang điểm partial phía trên là
phương pháp ước lượng của report, chưa được team phê duyệt. Test pass cùng
expected sai không đủ cho mức 50% của luồng bị ảnh hưởng. Điểm của owner dùng
mẫu số riêng, nên 28% M2 và 26% M1 không đo khối lượng hay năng suất tương đối.

| Milestone | Trọng số M1 / M2 / M3 | Điểm M1 / M2 / M3 | Căn cứ và gate còn thiếu |
|---|---|---|---|
| M01 governance/cost | 6 / 0 / 4 | 25 / — / 0 | Có repo harness, CI/config scaffold; ngày thật, budget, IAM/Billing và estimate chưa có evidence |
| M02 contracts/fixtures | 8 / 4 / 5 | 75 / 75 / 25 | M1/M2 có fixture/validator riêng, review còn pending; M3 có serving fixture nhưng analytics fixture/expected sai session và thiếu funnel grains, CLI/manifest và retry còn thiếu |
| M03 foundation/cloud smoke | 20 / 3 / 2 | 50 / 75 / 0 | Runtime, local Silver và M2 clean clone có proof; chưa đủ ba setup records, cloud smoke/cleanup và backup-operation proof |
| M04 small end-to-end | 18 / 14 / 17 | 50 / 50 / 25 | Silver thật giới hạn và ML fixture path đã có; M3 serving MemoryStore có tests nhưng analytics chưa reconcile ngay trên fixture; chưa có baseline thật hợp lệ, BigQuery/Firestore/cloud vertical run |
| M05 ~1M/resource pilot | 18 / 10 / 11 | 25 / 25 / 0 | M1 có sampling code; M2 có synthetic benchmark/readiness; chưa chứng minh complete-history ~1M end-to-end hoặc quyết định scale |
| M06 proposal | 5 / 3 / 6 | 0 / 0 / 0 | Chưa thấy proposal owner-approved; method notes chưa thay proposal |
| M07 full-data run | 21 / 11 / 12 | 0 / 0 / 0 | Chưa có complete two-month cloud run cùng exact workload manifests |
| M08 final evidence | 8 / 10 / 10 | 0 / 25 / 0 | M2 có checklist audit/freeze; chưa có final execution path/evaluation/release evidence, findings/cost package |
| M09 check-in/fixes | 4 / 3 / 4 | 0 / 0 / 0 | Chưa thấy course check-in và blocking-feedback closure records |
| M10 English report | 5 / 4 / 6 | 0 / 25 / 0 | M2 có method/limitations/AI draft; chưa có report 8–12 trang được owners ký |
| M11 reproduce/rehearse | 4 / 3 / 1 | 0 / 0 / 0 | Chưa có final frozen-package reproduction, slides và hai timed rehearsals; clean clone ban đầu chỉ tính ở M03 |
| M12 submit/cleanup | 2 / 1 / 1 | 0 / 0 / 0 | Chưa thấy green submission tag/receipt và final resource inventory |

| Phạm vi | Điểm có trọng số / tổng trọng số | Tiến độ ước lượng |
|---|---:|---:|
| M1 | 31 / 119 | **26%** |
| M2 | 18,25 / 66 | **28%** |
| M3 | 5,5 / 79 | **7%** |
| Project | 54,75 / 264 | **21%** |

So với bản trước audit bổ sung, chỉ hai điểm M3 được đổi: M02 50→25 và
M04 50→25. Phần credit giảm là `5 × 0,25 + 17 × 0,25 = 5,5`; M3 từ
11 xuống 5,5, project từ 60,25 xuống 54,75. Các tỷ lệ chưa làm tròn là
M1 26,05%, M2 27,65%, M3 6,96%, project 20,74%. Việc điều chỉnh phản ánh
evidence correctness được đọc lại; không có code bị mất hay scope bị cắt.
M1/M2 giữ điểm theo deliverables của mình; M3 M02 chưa đạt contract fixture,
còn M04 chưa đạt reconciliation của execution path, là hai acceptance riêng.

Chưa đủ evidence để đóng trọn milestone cấp team M01–M12. Vị trí hiện tại là
**foundation/contract local, một phần M04**, với preparation cho M05; chưa có
gate M04 cloud hay M05 ~1M được xác nhận. Không thể suy ra đang đúng/trễ tuần
nào vì ngày học và các ngày freeze trong `docs/milestones.yaml` còn `null`.

## 2. Branch nào mới nhất, code nào đã tích hợp?

“Commit mới nhất theo thời gian” khác “branch chứa đầy đủ các phần của team”.
Ngày giờ trong bảng là committer date; author date cũng đã lưu trong inventory.

| Remote branch | Tip | Ngày giờ commit (+07) | Đối chiếu với HEAD M2 |
|---|---|---|---|
| `origin/m3/p3-analytics-runner` | `8c46f14` | 12/11 00:25:58 | Remote tip mới nhất; 3 commits chưa có ở M2, net thêm 2 files |
| `origin/main` | `53c84dc` | 11/11 23:33:39 | Đã có toàn bộ; HEAD M2 có thêm 12 commits |
| `origin/m1/silver-m3-handoff` | `9b4416c` | 11/11 23:29:18 | Đã có toàn bộ |
| `origin/m3/analytics-serving-foundation` | `521d11f` | 11/11 22:33:14 | 2 commits fix/revert chưa có; net diff từ merge-base rỗng |
| `origin/m2/m02-evaluation-contract` | `6edb4b6` | 11/11 18:40:32 | Local M2 ahead 8 commits, không behind |
| `origin/m3/analytics-contract-review` | `504d80b` | 09/11 20:58:45 | Đã có toàn bộ |
| `origin/m1/phase3-verification` | `a34ae35` | 07/11 16:18:26 | Đã có toàn bộ |
| `origin/m1/phase3-runner` | `cfb8d0b` | 06/11 17:56:08 | Đã có toàn bộ |
| `origin/m1/phase2-local` | `68ab662` | 05/11 15:37:22 | Đã có toàn bộ |
| `origin/m1/m02-data-contract-fixtures` | `eeed7ba` | 03/11 15:29:00 | Đã có toàn bộ |
| `origin/m1/phase0-profiling` | `9a8707c` | 02/11 19:05:06 | Đã có toàn bộ |

| Local branch | Tip | Ngày giờ commit (+07) | Commits chỉ ở branch / chỉ ở HEAD M2 |
|---|---|---|---|
| `m2/m02-evaluation-contract` | `30af35d` | 12/11 01:27:00 | 0 / 0; checkout đang dùng, newest local tip |
| `m1/phase2-local` | `68ab662` | 05/11 15:37:22 | 0 / 20; toàn bộ đã có trong M2 |
| `main` | `3187ee8` | 03/11 15:41:47 | 0 / 21; local main cũ, sau `origin/main` 9 commits |

Hai local branches cũ đều là ancestors của HEAD M2. `origin/HEAD` là alias,
không phải branch thứ 12. Counts chỉ mô tả commits đã lưu trong Git;
readiness và report chưa commit được kiểm tra riêng trong working tree.

M3 runner có `scripts/run_analytics.py` và `tests/analytics/test_runner.py`.
Hai commits còn lại là fix/revert triệt tiêu nhau. So `origin/main...M3 runner`
là **4 / 3** commits riêng mỗi phía: M3 runner cũng chưa chứa toàn bộ main.
Vì vậy không nên chuyển sang M3 chỉ vì timestamp mới hơn.

Đối chiếu blobs còn xác nhận `src/analytics/rfm.py`, hai files fixture/expected,
`sql/analytics/validate_funnel.sql` và `src/serving/store.py` giống nhau ở HEAD M2,
`origin/main`, M1 handoff, M3 foundation và M3 runner. Hai lỗi analytics ở mục 3
chưa được sửa trên một branch mới hơn. Riêng `configs/analytics.yaml` ở main/M2
đã có producer-review metadata mới hơn M3 runner; metadata đó chỉ xác nhận
compatibility scope của M1, không chứng minh analytics business acceptance.

| Câu hỏi về code mới nhất | Kết luận sau kiểm tra toàn bộ branches |
|---|---|
| Tip có timestamp mới nhất trong mọi branches | Local M2 `30af35d`, 12/11 01:27; đây là docs commit, consumer code mới nhất ở `4fe3995` |
| Tip mới nhất đã publish trên remote | M3 runner `8c46f14`, 12/11 00:25:58; thêm prototype analytics runner/tests, thiếu 4 commits của main |
| Code đã tích hợp để M2 tiếp tục | Local M2: toàn bộ main/M1, ML và consumer; cộng readiness đang chưa commit |
| Phần code thực sự còn riêng ngoài M2 | Hai files runner/test M3; hai commits fix/revert còn lại có net diff rỗng |

**Base hợp lý cho M2 hiện là checkout M2 đang dùng.** Main/M1 đã tích hợp;
phần M3 analytics runner chưa merge không chặn ML vì cả hai đọc Silver độc lập.
Trước khi tích hợp runner đó cần sửa contract và test, không chỉ merge rồi coi
luồng chung đã hoàn tất. M2 code local mới hơn remote phải được review/publish
trong một bước Git riêng; dữ liệu/bundle ignored không đi qua `git pull`.

## 3. Evidence đã kiểm tra và các giới hạn

| Evidence | Kết quả có thể khẳng định | Chưa chứng minh |
|---|---|---|
| [M1 Phase 2](person1/ingestion/phase2_results.md), [handoff record](person1/evidence/silver-m3-handoff.json) | Bounded real Silver: 20.000 raw = 19.996 Silver + 4 duplicates + 0 quarantine; snapshot 17 files | Full-source, complete-user-history hoặc M2/M3 acceptance |
| [M1 Phase 3](person1/ingestion/phase3_results.md) | Shared runner, retry/reuse và lifecycle/cleanup tests bằng mock; local Spark rehearsal | Dataproc/GCS thật, hai business branches cùng chạy cloud |
| [M2 reproducibility](ml/local_readiness.md) | Clean clone tại `9edbd81`, 259 tests; hai synthetic refits cùng input; benchmark tới 500.000 scoring pairs | Máy mới hoàn toàn, pilot ~1M events, peak memory/spill hoặc real accuracy |
| [M2 → M3 fixture](ml/m3_handoff.md), [consumer](ml/serving_consumer.md) | ZIP độc lập, 3 known-user read-backs và unknown fallback PASS tại bên gửi | M3 đã nhận/ack, Firestore Emulator/server hoặc release |
| [Silver readiness](ml/silver_readiness.md) | Read-only inspection sample thật: schema/bytes hợp lệ trong scope ML nhưng population và workload gates chưa đạt | Training/evaluation hoặc real-data recommendation export |
| Full local verification 16/11 | Log ghi quality, Spark smoke, **301 tests pass**, 2 deprecation warnings, 444,60 giây | Cloud/full-data, human acceptance, remote CI hoặc tests của runner M3 chưa merge |
| Audit bổ sung 16/11 | Đối chiếu lại toàn bộ branches, tính counts độc lập trên đúng 8 development Parquet đã hash và kiểm tra analytics fixture; phát hiện hai correctness gaps dưới đây | Acceptance nghiệp vụ M3, model fit, real final test hoặc cloud run |

Báo cáo này đọc lại log 301 tests và đối chiếu code identities; không chạy lại
training hay toàn bộ suite chỉ để viết tài liệu. Audit bổ sung chạy checks riêng
và regression tests liên quan; kết quả được ghi riêng với log 301 tests cũ.
Readiness report hiện khớp SHA-256 của
hai files đã dùng: `scripts/check_ml_readiness.py` và `src/models/preparation.py`.
Log suite: `artifacts/ml-readiness-verification-20261116.log` (local, ignored).

Readiness receipt:
`artifacts/silver-readiness-20261116/attempt-01/readiness.json`.
Input Silver manifest SHA-256:
`066db106a0d3045a588ffa7959f8743b14d250587064a43997e56d8679b7dd9a`.
Handoff ZIP M2 fixture vẫn khớp SHA-256:
`7eb3fbc246eab3864e0f0ba885588a926c2b4fcfa0627a92415db8af96f029ed`.
Các receipts/logs/data này tiếp tục nằm ngoài Git; không cần đưa Parquet vào
commit để chứng minh tiến độ.

### Silver thật hiện có: vì sao chưa chạy được baseline?

| Đại lượng | Quan sát được |
|---|---:|
| Development train / holdout events | 9.996 / 10.000 |
| Positive train interactions | 7.026 |
| Train users / train candidate items | 2.867 / 4.148 |
| Holdout purchase events / distinct user-item pairs | 102 / 86 |
| Holdout purchase users / cold purchase users | 79 / 79 |
| Eligible label pairs / evaluation users | **0 / 0** |
| Scoring pairs nếu generate cho all train users | **11.892.316** |

Sample lấy first 10.000 logical records mỗi CSV, chỉ có ngày 01/10 và 01/11.
Cả 79 holdout purchase users không có trong positive train mapping. Không được
hiểu thành mọi holdout user đều cold hoặc dữ liệu không có purchase.

Ba blockers độc lập:

1. **Population:** không có warm eligible labels; không thể báo MAP/Recall hợp lệ.
2. **Scoring:** 11.892.316 pairs vượt cap 1.000.000 của exact Cartesian scorer;
   train interactions vẫn dưới cap 100.000.
3. **Serving scope:** export hiện dùng all 2.867 train users, consumer local
   chỉ nhận tối đa 20 served users. Cần scope/manifest riêng, không thu nhỏ
   evaluation population để vừa loader.

Tăng caps không sửa population rỗng và không chứng minh đủ RAM/thời gian.
Không đổi purchase objective, windows hay known-user rule để làm sample pass.

Bộ số pilot ~1M từng được trao đổi (314.804 interactions, 89.124 users,
46.897 items) **chưa có exact manifest/log để xác minh trong phạm vi audit này**.
Nếu users/items đúng là generation users/train candidates thì tích là
4.179.648.228 pairs; phép nhân đúng không chứng minh pilot đã chạy thành công.
Không trộn bộ số đó với receipt Silver 20k vừa kiểm tra.

### Analytics M3: hai correctness gaps còn tồn tại trên branches hiện có

**Funnel làm mất nhóm và purchases.** [Implementation](../src/analytics/rfm.py)
bỏ nhóm khi `views == 0` (lines 114–115), trong khi contract yêu cầu giữ grain,
trả `null` cho tỷ lệ có mẫu số zero và reconcile event totals. Chạy trên đúng
[fixture](../tests/fixtures/silver_fixture.csv) hiện tại cho kết quả:

| Đại lượng | Input fixture | Funnel output hiện tại |
|---|---:|---:|
| Date/category grains | 8 | 5 |
| Views | 6 | 6 |
| Carts | 2 | 2 |
| Purchases | **12** | **6** |

Ba nhóm bị bỏ là 2019-10-05/beauty, 2019-10-11/sports và 2019-11-30/games.
Probe chỉ có cart/purchase mà không có view cũng trả `[]`.
[Expected](../tests/fixtures/silver_expected.json) ghi cùng output thiếu nên
[fixture tests](../tests/fixtures/test_silver_analytics_contract.py) vẫn pass.
[SQL validation](../sql/analytics/validate_funnel.sql) còn lọc
`WHERE view_to_cart_rate IS NOT NULL`; cần đối chiếu totals trên mọi grain.
M3 phải sửa logic, oracle và reconciliation trước BigQuery/findings.

**Session fixture sai producer rule.** Derived session phải mở mới khi gap
giữa hai events liên tiếp của user lớn hơn 1.800 giây. Bốn markers
`fp_005`, `fp_012`, `fp_014`, `fp_016` đang cần session mới; hai trường hợp
làm sai purchase-session frequency:

| Synthetic user | Khoảng cách hai purchases | Fixture/expected hiện tại | Theo producer rule |
|---|---|---:|---:|
| 5 | 60 phút | frequency 1 | frequency **2** |
| 7 | 60 phút | frequency 1 | frequency **2** |

Hàm RFM đếm distinct session đã được cung cấp; phải sửa fixture và expected
theo producer, không đổi định nghĩa frequency thành purchase-event count.
F-score vẫn có thể bằng nhau do thresholds; frequency sai vẫn vi phạm contract.
Fixture còn dùng fingerprints `fp_...` và thiếu `source_user_session_valid`;
nó hiện là input hẹp cho logic analytics, chưa phải shared Silver fixture đã
qua full producer/ML validator. Cần fixture có provenance phù hợp cho handoff.

Các gaps này thuộc M3, M1 review producer compatibility. M2 ghi nhận/review
semantics và tiếp tục ML trên fixture riêng; M2 không có dependency vào việc
sửa Gold. `configs/analytics.yaml` ghi approved trong phạm vi technical review
của M1 không đóng hai gaps nghiệp vụ này.

## 4. Trạng thái và việc còn lại của từng member

### M1 — Platform/Data

Đã có runtime/dependency lock, setup/harness/CI files, profiler/uploader code,
CSV parsing và quarantine/dedup/session rules, deterministic sampling code,
immutable manifests, package ZIP và shared runner. Silver thật giới hạn đã có
reconciliation/hash/schema proof. Cloud lifecycle và failure cleanup mới được
chứng minh bằng mock/local.

Việc còn lại:

- **M01/M03:** chốt ngày/availability/budget/resource/IAM, service-model rationale
  và pre-run estimate với M3; đủ setup records; upload Bronze và smoke GCS trên
  Dataproc thật, có driver/executor imports, read-back và cluster-absence proof;
  hướng dẫn M2 backup operation. Có CI YAML không tự chứng minh branch protection.
- **M04:** cung cấp development Silver cohort có history qua train/holdout;
  phối hợp consumer checks và đưa cả analytics/ML thật vào shared runner.
- **M05:** stable-hash complete-user-history sample trên declared study input,
  khoảng 1M events; rerun và đo resource/runtime/input partitions; ghi quyết định
  config và exact evaluation/generation/served scopes. Chọn user trên prefix
  đã cắt ngắn không phục hồi history ngoài prefix đó.
- **M06–M12:** đóng phần proposal; full-source controlled run và cleanup;
  final platform/quality/performance evidence, report section, feedback fixes,
  final reproduction/rehearsals và resource inventory.
- **Shared reuse:** tách stage identity theo feedback trước khi cam kết retry
  độc lập qua các commit thay đổi module khác (xem mục 5).

### M2 — ML

Đã có protocol/fixture/oracle; temporal split trước aggregation/maps; positive
preferences; cold diagnostics và frozen evaluation users; popularity và
evaluator chung; fixed implicit ALS/save-load; raw-ID top-K/fallback export;
ML runner adapter; local/GCS I/O với mocked transport; reproducibility và bounded
synthetic benchmark; fixture consumer/rehearsal và readiness inspector thật.
Đã có blockwise exact scorer và telemetry/validator trong ML runner; xem
[implementation, equivalence và resource observations](ml/block_scoring.md).
Không cần chờ Gold của M3 để tiếp tục các phần này.

Việc còn lại, ngoài review/publish phần readiness chưa commit:

- **M02 acceptance:** M1 xác nhận input compatibility, M3 xác nhận semantics
  và serving boundary. Config vẫn `pending_consumer_review`; final-window
  metadata checksum đã có nhưng real `data_sha256` còn `null`.
- **M04:** baseline ALS/popularity trên accepted development Silver có eligible
  users; compare cùng labels/candidates/population; publish real raw-ID exports;
  M3 tự kiểm tra và acknowledge. Fixture ZIP bên gửi chưa phải real output.
- **M05:** kiểm chứng scoring/mapping ở scale thật, exact scope manifests, resource
  benchmark và repeatable ~1M development run; đo model size, missing predictions,
  generation/served counts, memory/spill bên cạnh duration.
- **M07/M08:** final execution path hiện chưa có — CLIs đang là development;
  cần chuẩn bị stage tách biệt và synthetic tests trước, rồi accepted full-source
  input/freeze/authorization mới train trên final-train partition và mở final test.
- **M09–M12:** ML check-in fixes, owner-signed report, final frozen reproduction,
  presentation/rehearsals và submission evidence.

### M3 — Analytics/Serving/Report

Đã có RFM/funnel config và pure-Python implementation, fixtures/expected/tests,
SQL validation/finding files; serving schema, MemoryStore write/read/fallback/
activation/rollback tests. Remote analytics runner là prototype local chưa merge.
Có implementation nhưng analytics vẫn `in-development`: funnel reconciliation
và session fixture sai ngay trong scope synthetic. Serving có verification
trên MemoryStore; Firestore Emulator/backend và independent consumer acceptance
còn pending.

Việc còn lại:

- **M01/M03:** hoàn tất setup record của chính M3; xác minh cloud controls/cost
  estimate/Billing export với M1. Record đang để trống không chứng minh máy M3
  chưa chạy được, nhưng chưa đủ evidence để đóng setup gate.
- **P0 / M02/M04 analytics correctness:** giữ mọi date/category grain kể cả
  không có view; tỷ lệ zero-denominator trả null; đủ 12 fixture purchases và
  8 grains; sửa derived sessions/frequency và fixture fingerprints/provenance.
  Bổ sung independent totals/session checks, sửa SQL không loại null-rate groups.
- **M02/M04 analytics integration:** chuẩn hóa CLI/common manifest, validator và immutable
  attempts; tránh `silver.collect()` toàn bộ khi đi lên scale; nhận đúng completed
  Silver và reconcile nghiệp vụ. Implement/test route BigQuery đã chọn
  `gcs_parquet_load_api`, hiện sink chỉ ghi JSONL local hoặc báo cloud route chưa
  cấu hình. Cần actual load/read-back/query job/table IDs.
- **M02/M04 serving:** independent receipt acceptance từ M2; Firestore Emulator
  và backend thật, loader retry/version tách model, bounded load, 20 known-user
  reads, unknown fallback và rollback. MemoryStore không phải Firestore Emulator.
- **M05/M07/M08:** ~1M/full-data RFM/funnel, saved SQL và 1–2 findings có exact
  versions/denominators/caveats; serving version đã validate từ model thật;
  estimate-vs-actual cost gồm direct/shared/unlabelled, before credits/credits/net.
- **M06/M09–M12:** assemble proposal, board/check-in/feedback, English report
  8–12 trang và AI log theo section, slides/hai rehearsals, green tag/receipt,
  archive giữ đúng cấu trúc plans và link check. M3 không viết thay claims chưa
  được M1/M2 xác nhận.

## 5. Consistency gaps cần giải quyết trước tích hợp

| Điểm đối chiếu | Code hiện tại / kết luận | Owner và bước cần làm |
|---|---|---|
| Funnel correctness | Bỏ `views == 0`, fixture còn 5/8 grains và 6/12 purchases; expected/tests cũng ghi output thiếu; SQL lọc null rates | M3: giữ groups, null-safe ratios và reconcile mọi event totals; M1 review Silver scope; sửa trước BigQuery/findings |
| RFM fixture/session | 4 markers sai derived session; users 5/7 có frequency 1 thay vì 2; fingerprints còn placeholders | M3 + M1: sửa fixture/oracle theo producer, kiểm gap 30 phút và input compatibility; không đổi frequency definition |
| Python package distribution | `build_job_package.py` tạo `.zip`; runner dùng `--py-files` và distributed config; smoke có executor import check | M1: phần code phù hợp feedback, còn live-cluster proof; không cần đổi sang wheel |
| `model_version` và retry loader | Store/collection/pointer vẫn dùng model version; chưa có `serving_version`, `attempt_id`, `export_manifest_id` riêng | M3, M2 review: failure lần 1 → collection mới lần 2, cùng model/export; pointer cũ giữ nguyên; không retrain |
| Stage reuse qua commit | Runner `validate_stage` so `code_sha` và whole source package; chưa có stage-specific artifact identity | M1 + affected owners: giữ commit để trace, so closure/runtime/input/config liên quan để reuse; không chỉ bỏ SHA check |
| Full-data và final test | Development path giữ test access tắt; chưa có final stage | M2: M07 train chỉ đủ điều kiện trong train partition; M08 mở test sau freeze. Đọc full two-month scope không cho phép train bằng test rows |
| CSV reconciliation | Parser giữ logical records sai số field với structural error; raw count tính trên classified records trước split | M1: đã có code/tests cho yêu cầu này; không cần dựng parser thứ hai |
| K=10 / M3 fixture K=3 | `serving_ml_local.yaml` lấy requested K từ ML protocol; fixture có 3 candidates nên effective K=3 | M2/M3: bridge local giải quyết trường hợp fixture; còn review shared contract và real-data read-back, không tự đổi requested K xuống 3 |
| Generation và serving | Export config `all_train_users`; consumer max 20; evaluation users độc lập trong preparation | M2 + M3: versioned generation/served manifests và loader scope; giữ mọi frozen evaluation user trong metrics |
| M3 stage interface | Remote runner nhận `--manifest`, không có validator-only mode/common receipt; ràng buộc analytics attempt trùng Silver; ghi đè path có sẵn | M3 + M1: sửa adapter/manifest/retry và integration tests trước khi đưa vào shared runner |
| M3 runner scalability | Remote runner `silver.collect()` rồi xử lý Python; 3 tests chỉ kiểm helper uniqueness | M3: bounded local mode rõ ràng hoặc distributed transforms; test stage thật, failure/retry và manifest validation |
| Analytics verify scope | Harness trỏ `tests/features`, thư mục chưa có; tests hiện ở `tests/fixtures/test_silver_analytics_contract.py` | M3/M1: đồng bộ vị trí tests và verify scope; suite `all` pass không làm scope analytics hợp lệ |
| Governance vs implementation | Resource names/budget/dates còn `null`; `scale_scope_freeze`, feedback deadline và hai rehearsal dates còn thiếu keys trong milestones; nhiều config status pending | Owners bổ sung đủ fields/quyết định và human acknowledgements; không đổi status chỉ vì local tests pass |

## 6. M2 làm được ngay và phần phải chờ

M2 sở hữu preparation, ALS/popularity, evaluation và raw-ID export. M3 sở hữu
analytics, BigQuery, Firestore và report assembly; M1 sở hữu input/runtime/cloud.
Các lỗi M3 được ghi để review và phối hợp, không chuyển thành backlog sửa code
analytics của M2. M2 vẫn viết và ký section ML của proposal/report.

| Ưu tiên / task | M2 có thể tự làm ngay? | Acceptance cần đạt / dependency |
|---|---|---|
| **P0 — chốt readiness work** | Có: review code/diff/docs/test logs đang có, chuẩn bị commit nhỏ theo yêu cầu Git riêng | Giữ production guard không cho zero evaluation users; không gọi report inspection là training receipt; bộ 301 tests đã có log |
| **Scoring blockwise — local implementation xong** | Đã có code, equivalence tests và synthetic resource observations (mục 9) | Score table tối đa 32.768 pairs; total cap vẫn 1M; benchmark chưa chứng minh giảm tổng RAM hoặc pilot readiness |
| **P0 — tách generation/served scope** | Có phần implementation/fixture/proposal; formal contract cần M3 review | Prediction attempt cho toàn frozen evaluation set; generation và served subsets được khai báo riêng, deterministic/versioned; loader bound không làm giảm evaluation population |
| **P1 — final-stage code và audit** | Có trên synthetic fixtures, không đọc test thật | CLI/manifest riêng, final-train/test boundaries, freeze identities và explicit access guard; real execution chờ accepted data/freeze/authorization |
| **P1 — method/report/presentation draft** | Có | Viết English method/leakage/cold-start/limits/AI notes, bảng kết quả placeholder rõ; không bịa real metrics/runtime/cost |
| Fixture handoff acceptance | Bên gửi đã chuẩn bị; không thể tự hoàn tất acceptance | M3 nhận ZIP, kiểm hash, chạy độc lập, gửi ack; publish code/delivery theo bước team cho phép |
| Real development ALS/popularity/export | **Chưa** với sample hiện có | M1 completed Silver cohort có full history trong declared development window và warm eligible labels; M2 readiness trước fit; scoring/scope gates đạt |
| ~1M end-to-end pilot | **Chưa** | M1 stable-hash complete-history development input; các stages tích hợp; resource/scope quyết định rõ, không chỉ tăng caps |
| Cloud smoke/full-data run | **Chưa** | M1/team project/region/IAM/budget/bucket, immutable bundle, TTL/cleanup, job/output proofs |
| Real final test/release | **Chưa** | Accepted input/data checksum, reviewed frozen code/config/model/maps, authorization; M3 validate serving và release approvals theo policy |

### File map và thứ tự thực hiện dành cho M2

| Thứ tự | Code/config hiện tại | Deliverable M2 cần hoàn thành |
|---|---|---|
| 1 — chốt readiness evidence | `scripts/check_ml_readiness.py`, `src/models/preparation.py`, readiness/preparation tests và `docs/ml/silver_readiness.md` | Review thay đổi đang có; giữ default guard không cho zero evaluation users; chuẩn bị thay đổi Git riêng có exact source/config/checksums |
| 2 — scorer đã có local | `src/models/scoring.py`, `src/models/als.py`, `src/models/run_als.py`, `configs/als.yaml` và scorer tests | Context quản lý disk state, exact ranking và per-block bound; resource observations đã ghi, real-data/scale acceptance còn thiếu |
| 3 — scope/export | `src/models/export_serving.py`, `src/models/serving_export.py`, `configs/serving_export.yaml` và export tests | Frozen evaluation users đều có prediction attempt; generation set và served subset deterministic/versioned; bỏ ràng buộc hiện tại `served_users == generation_users` qua contract đã review |
| 4 — final path trên synthetic | `src/models/protocol.py`, `src/models/prepare_training_data.py`, `src/models/run_ml.py`, evaluation protocol và tests | Thiết kế execution path/validator riêng cho final-train/test; development commands tiếp tục không đọc final data; real access chờ freeze/authorization |
| Song song — review/report | `docs/ml/local_readiness.md`, protocol/export/handoff docs | M1 xác nhận input; M3 review semantics/export và nhận fixture; M2 soạn method/limitations/AI disclosure và ghi owner/ETA cho dependency |

Primary task kế tiếp là scope/export; readiness review, contract review và
report là review/fallback lane. Không mở
đồng thời nhiều primary tasks. Sửa scope cần M3 review để consumer cùng hiểu
manifest; M2 có thể hoàn thiện code/tests/proposal trên fixture trong lúc chờ.

Scoring được giới hạn bộ nhớ không có nghĩa hết chi phí U×I. Blockwise exact
top-K vẫn có thể cần tính toàn bộ dot products; phải đo workload. Spark ALS
recommendation API hoặc approximate search chỉ là phương án khảo sát: sorting
K phần tử đã lấy không sửa được tie ở biên K, và đổi candidate/approximation
semantics cần protocol review. Không khẳng định 4 GB local đủ cho pilot khi chưa đo.

Tuning S04, diversity/reranking C03 và thêm harness/framework không phải ưu tiên
lúc này. Baseline-only vẫn là chiến lược đang versioned; M2 không cần tìm model
“tốt nhất” trước khi giao baseline thật cho M3.

## 7. Trình tự tiếp theo đề xuất cho team

1. **M2 primary:** scope/export trên synthetic fixtures sau task scorer local;
   review/publish readiness trong một thay đổi riêng. Giữ một
   primary task và một review/fallback task.
2. **M1 input request:** completed development Silver manifest mới, source/window/
   stable user-selection provenance, complete history qua train/holdout, exact
   config/code/checksums và coverage/counts. Cohort không được chọn bằng final
   labels; không dùng prefix-truncation thay complete history. M2 chạy readiness
   trước train. Nếu đã có pilot khác, owner cung cấp exact receipts để audit lại.
3. **M3 parallel:** sửa funnel/session fixture/reconciliation trước khi chốt
   analytics acceptance; review fixture receipt/ML semantics, sửa stage
   adapter/verify scope, triển khai serving retry identity và Firestore Emulator.
   Cost SQL/report skeleton tiếp tục độc lập; analytics không chặn ML bằng Gold.
4. **Team gate:** điền official/derived dates, budget/resources và evidence cloud;
   producer/consumer pair ghi ack/owner/ETA cho từng handoff. Proposal M06 có thể
   hoàn thiện từ design/method/initial feasibility, không phải chờ M04/M05 xong.
5. Khi input/scoring/scope đạt: **real baseline → M3 independent acceptance →
   small cloud vertical run → ~1M pilot → full-data config freeze → M07/M08**.
   M07 train trên train partition; final test thuộc M08 sau freeze, không dùng
   final metrics để chọn parameters. Retry serving không retrain model.

Khi bổ sung evidence, cập nhật đúng dòng milestone và công thức, giữ phiên bản
báo cáo theo ngày. Không đổi thành “complete” chỉ vì agent đã viết code hoặc
test fixtures pass; owner/reviewer xác nhận phần việc của mình trước khi đóng gate.

## 8. Kiểm chứng của lượt audit bổ sung

- Branch inventory: fetch thành công; đủ 3 local + 11 remote branches, không
  tính alias; HEAD M2 chứa toàn bộ main; M3 runner còn 3 commits riêng với đúng
  2 net files. Không có branch mới sửa hai analytics gaps đã nêu.
- Independent business audit: đúng 8 development Parquet đã đối chiếu SHA-256,
  tối đa 20.000 events; counts khớp bảng Silver và zero evaluation users. Không
  train, tạo recommendations hoặc đọc real final-test data.
- Fixture correctness audit: chạy implementation hiện tại, đối chiếu totals
  và tự derive sessions từ timestamps; xác nhận funnel/session gaps. Tests
  hiện có pass không đóng các gaps mà expected/coverage chưa bắt được.
- Regression chạy mới: **36 tests pass**, 0 failures/errors, trong **38,10 giây**;
  gồm 20 readiness/preparation cases và 16 analytics fixture/readiness/serving
  cases. Lệnh: `docker compose run --rm -T dev pytest -q -p no:cacheprovider
  tests/models/test_readiness.py tests/models/test_preparation.py
  tests/fixtures/test_silver_analytics_contract.py
  tests/fixtures/test_silver_readiness.py tests/serving/test_store.py`.
  Full suite **301 tests** là kết quả từ log cũ đã đọc, không phải lần chạy lại
  trong lượt audit này; không gồm runner M3 chưa merge.
- Document check: `powershell -NoProfile -ExecutionPolicy RemoteSigned -File
  scripts/verify.ps1 -Scope repo` **PASS**; local Markdown links/manifest JSON
  syntax và `git diff --check` đạt. Kiểm thêm whitespace của report mới chưa
  track. Scope repo không xác nhận nghiệp vụ, runtime hay cloud.
- Math/identity check: đủ 12 milestone rows, từng trọng số khớp root plan;
  totals/rounding khớp bảng đầu; source hashes của business audit và toàn bộ
  14 branch tips vẫn khớp. So SHA-256 với baseline trước sửa xác nhận chỉ report
  và mục lục đổi, các files có sẵn khác được bảo toàn.

Evidence local, ignored: `artifacts/progress-audit-20261116/attempt-01/`, gồm
`branches.json`, `business-evidence.json`, `arithmetic.json`, `preservation.json`,
source checksums, logs/tests và bản report trước sửa. Đây là audit evidence,
không phải completed training receipt
hoặc consumer acceptance. Điểm được tính lại từ 12 milestone rows:
trọng số **119/66/79**, credit **31/18,25/5,5**, tổng **54,75/264**.

Phạm vi chỉnh sửa của lượt audit ở mục 8 là report và mục lục. Các thay đổi readiness,
fixtures và setup có sẵn được giữ nguyên; không commit/push/merge trong lượt
audit. Ownership và human acceptance của M1/M2/M3 tiếp tục theo policy repo.

## 9. Bổ sung task M2: blockwise exact scorer — 16/11/2026

Đã thêm `src/models/scoring.py`, nối vào `models.run_als` và giữ Cartesian
reference cho đối chiếu. Default 128 users × 256 items: score table tối đa
32.768 pairs; vẫn kiểm tra tổng cap 100.000 train interactions / 1.000.000
scoring pairs. Không đổi weights/windows/candidates/K, không giảm evaluation
population và không thêm dependency.

Scorer gộp partial top-K với tie theo raw product ID, giữ cold-user/invalid-score
guards, quản lý checkpoint DISK_ONLY trong context và cleanup cả khi lỗi.
Mode này yêu cầu dynamic allocation tắt; cloud/static-cluster còn cần M1 smoke.
Receipt có block telemetry và validator; historical configs không có `scoring`
giữ Cartesian path. Source/config task chưa commit, nhận diện bằng checksums
trong `artifacts/ml-block-scoring-20261116/attempt-01/`.

Focused tests: **42 pass**; full `verify.ps1 -Scope all` đạt quality, Spark smoke
và **323 tests pass** trong **488,70 giây**, có 2 deprecation warnings cũ.
Synthetic benchmark có exact output equivalence.
Case 512×512 giữ 262.144 total pairs nhưng score table lớn nhất còn 32.768.
Observations hiện tại chưa chứng minh speedup hoặc giảm tổng JVM RSS; không
nâng cap và không coi pilot/full-data đã được mở khóa. Số đo/giới hạn đầy đủ ở
[block scoring](ml/block_scoring.md).

Các receipts/readiness/ZIP trước task được giữ nguyên như historical evidence.
Population 0 của Silver 20k và generation/served scope vẫn cần xử lý. Task
local này không đóng M05 ~1M/cloud gate, nên bảng credit ở mục 1 giữ nguyên.
