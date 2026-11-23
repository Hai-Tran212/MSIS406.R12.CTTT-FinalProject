# Decision log

Các mặc định trích từ plan không thay thế quyết định chốt phiên bản/tài nguyên của team. Baseline local được ghi dưới đây; team/Dataproc freeze vẫn cần review và evidence riêng.

| ID | Ngày | Vấn đề / lựa chọn | Owner | Người review | Evidence / issue | Trạng thái |
|---|---|---|---|---|---|---|
| ENV-001 | 2026-11-02 | Setup local Python 3.11.14 / Java 11.0.29 / Spark 3.5.3, Cloud CLI 591.0.0, Git/Docker dùng bản tương thích có sẵn | Setup ban đầu, M1 tiếp nhận quản lý | M2/M3 chưa review | `docs/person1/setup/local_setup_result.md`, `configs/toolchain.lock.json` | Local verified; team/cloud pending |
| ML-001 | 2026-11-06 | Đề xuất baseline-only, purchase/K=10, weights 1/3/5/0, development và final windows riêng; seal metadata, fixture/expected độc lập | M2 | M1 compatibility / M3 semantics chưa review | [Protocol và review scope](ml/protocol.md), `configs/evaluation_protocol.yaml` | Draft; chờ consumer review và accepted real input |
| ML-002 | 2026-11-06 | Đề xuất popularity score bằng tổng train preference; tie theo raw product ID, evaluator chung giữ frozen population và repeat purchases | M2 | M1 input / M3 semantics chưa review | [Baseline/evaluator](ml/popularity.md), `configs/popularity.yaml` | Draft; synthetic verified, real-data/consumer acceptance pending |
| ML-003 | 2026-11-06 | Đề xuất implicit ALS baseline cố định; bounded exact scoring giữ raw-ID ties tại K; save/load trước shared evaluation và popularity comparison | M2 | M1 input / M3 semantics chưa review | [ALS local](ml/als.md), `configs/als.yaml` | Draft; local tests, real-data/scale/consumer acceptance separate |
| ML-004 | 2026-11-07 | Đề xuất raw-ID export cho all train users, global popularity fallback cùng content-bound development version; incomplete predictions fail export, consumer checks không cần training inputs | M2 | M3 schema/fallback chưa review | [M2 → M3 fixture/handoff](ml/serving_export.md), `configs/serving_export.yaml` | Draft; fixture-local implementation, consumer acceptance pending |
| ML-005 | 2026-11-07 | Thêm outer ML adapter giữ shared runner metadata và ba child receipts trong cùng attempt; code Silver/ML thật trên development fixture, analytics placeholder | M2 | M1 runner / M3 export chưa review | [Runner integration](ml/runner_integration.md), `configs/pipeline_ml_local.yaml` | Local fixture integration; real-data/cloud và consumer acceptance separate |
| ML-006 | 2026-11-11 | Đề xuất explicit GCS development I/O, graph config trong immutable bundle, create-only attempts và durable config identities qua runner | M2 | M1 shared I/O/config/package / M3 export chưa review | [Remote I/O, tests và handoff](ml/remote_io.md) | Transport-mocked verification; real GCS/Dataproc smoke pending |
| DATA-001 | 2026-11-11 | M1 xác nhận Silver fields/types, UTC, derived sessions và study-window compatibility cho analytics; đóng gói snapshot config đúng checksum để bàn giao run cũ | M1 technical review, AI-assisted | M3 consumer acknowledgement và independent PR review pending | `docs/person1/ingestion/silver_m3_handoff.md`, `docs/person1/evidence/silver-m3-handoff.json` | Producer verified; business/cloud/consumer acceptance pending |
| SCOPE-001 | 2026-11-13 | Theo người dùng xác nhận yêu cầu giảng viên: hiện chạy local; cloud chỉ cần sample đủ minh chứng, không cần 100% CSV. Ưu tiên small path thật và validation/retry; không tự chạy ~1M/full-source trước demo sample | Người dùng xác nhận scope; M1 ghi nhận | Không tự suy ra thêm quyết định IAM/budget/resource hoặc consumer approval | `README.md`, `docs/person1/ingestion/phase4_results.md` | Scope hiện hành; cloud chưa thực thi |
| ML-007 | 2026-11-16 | Đề xuất blockwise exact ALS scoring 128 users × 256 items, giữ total caps và ranking protocol; context quản lý DISK_ONLY local checkpoints, dynamic allocation phải tắt | M2 | M1 runtime / M3 ranking-export review pending | [Block scorer và measurements](ml/block_scoring.md), `configs/als.yaml` | Synthetic verified; benchmark không chứng minh giảm tổng RSS; real-data/cloud/consumer acceptance pending. Config không có `scoring` giữ Cartesian path; rollback code/config bằng reviewed change và attempt mới, không sửa receipt cũ |
| ML-008 | 2026-11-16 | H01 theo scope rút gọn dùng trực tiếp preparation → run_als cho ALS/popularity; giữ protocol/caps và đường adapter/export lịch sử; đóng gói exact source/config/commands cho M1/M3 | M2 | M1 input/integration, M3 evaluation/reproduction | [H01 local comparison](ml/h01_local_handoff.md) | Prepared for consumer review; sender fixture evidence đi kèm bundle, chưa là acceptance hoặc real-data quality result |
| DATA-002 | 2026-11-17 | M1-01/H01 kiểm bản tích hợp `22a17ff` từ archive M2: giữ exact config bytes và dùng direct CLIs trên synthetic fixture; giữ nguyên windows/weights/K/caps và các lượt chạy cũ; tái lập dùng namespace mới | M1 technical verification, AI-assisted | M2 acknowledgement, M3 semantics và independent human review pending | [M1 H01 verification](person1/ingestion/h01_local_acceptance.md), `docs/person1/evidence/h01-m1-local-acceptance.json` | M1 local technical evidence; không tự đổi protocol status, nghiệm thu H02 hoặc đóng F05 |
| DATA-003 | 2026-11-17 | Theo chỉ đạo người dùng "chốt theo m2", M1 áp dụng H01/config M2 làm baseline H02: caps 100k interactions/1M all-train scoring pairs, local[2]/driver 1g/shuffle 4; mục tiêu planning hàng chục/hàng trăm eligible users và báo coverage thực theo review M2. M2 chưa đặt exact minimum quality count, total-RAM hoặc wall-time cap; không tự thêm ngưỡng hoặc đổi sampling theo labels/metrics | Người dùng chọn baseline; M1 ghi nhận | M2/M3 tiếp tục kiểm exact H02 input và quality suitability | [M1 baseline áp dụng](person1/ingestion/h01_local_acceptance.md), [M2 H01](ml/h01_local_handoff.md), M2 scope review (`docs/new_scope_plan_review_20261116.md`, historical Git version) | Baseline planning được người dùng chốt; không tự ghi M2 acknowledgement, global protocol acceptance hoặc H02 đạt |
| DATA-004 | 2026-11-17 | H02 selection v1 cố định trước readiness: `modulo=10000`, bucket `[0]`, giữ mọi event của selected users trong `[2019-10-01,2019-11-15)` UTC; tỷ lệ 10x smoke cũ được chọn để tăng coverage trong budget, chưa bảo đảm số eligible users/workload. Dùng sampler/Silver cũ và namespace mới; không chọn user bằng labels/metrics, không sửa policy/config/run cũ | M1 theo baseline DATA-003 | M2 workload/readiness; M3 coverage review | `configs/cohort_h02_v1.yaml`, `artifacts/cohort-h02-20261117/preflight.json` | Policy được ghi trước lượt scan; kết quả và consumer acceptance theo evidence H02, không suy từ tỷ lệ sampling |
| DATA-005 | 2026-11-17 | V1 có 4 evaluation users dù đạt caps (2.190 interactions, 486.956 pairs). Trước fit/quality metrics, khai báo v2 `modulo=20000`, buckets `[0,5000,10000]`: giữ toàn bộ v1, thêm một hash bucket cố định, tỷ lệ 1,5x. Kiểm lại caps M2, không nâng limits hoặc chọn từng user bằng labels; giữ v1 nguyên trạng. Development-holdout diagnostics đã ảnh hưởng quyết định sizing, cần disclosure | M1 theo mục tiêu coverage và baseline DATA-003 | M2 readiness/workload; M3 coverage | `configs/cohort_h02_v2.yaml`, `artifacts/cohort-h02-20261117/readiness.json` | V2 được khai báo trước readiness của v2; chưa tự coi là quality cohort hoặc independent final test |
| DATA-006 | 2026-11-17 | V2 có 11 evaluation users nhưng all-train scoring 427 x 2448 = 1.045.296 vượt cap 1M. Trước fit/metrics, v3 giữ hash residues 0–95 modulo 101 trên CSV cohort v2 đã giữ history đầy đủ: giảm nhẹ workload bằng selector độc lập nhãn, giữ mọi event của retained users. Dùng lại sampler/Silver, không sửa ML/caps; ghi parent-v2 lineage và kiểm toàn history theo retained users | M1, resource-only cohort adjustment trước freeze | M2 readiness; M3 coverage/lineage review | `configs/cohort_h02_v3.yaml`, `artifacts/cohort-h02-v2-20261117/readiness.json` | Policy v3 khai báo trước v3 readiness; dữ liệu v1/v2 không đổi; không gọi derived-cohort replay là một lần source extraction độc lập |
| DATA-007 | 2026-11-17 | Chọn H02 v3: 8.419 raw/567 users -> 8.412 Silver + 7 duplicates + 0 quarantine; 11 evaluation users, 3.017 interactions, 410 x 2380 = 975.800 pairs đạt caps M2. Full retained history và clean-source/data receiver replay đã kiểm; source/ML/caps cũ giữ nguyên; ZIP bàn giao có source, primary data, parent lineage và direct CLIs | M1 producer verification, AI-assisted | M2 acknowledgement và M3 coverage/quality review pending | [H02 handoff](person1/ingestion/h02_cohort_handoff.md), `docs/person1/evidence/h02-cohort-validation.json` | M1-02/M1-03 hoàn thành phần kỹ thuật; H03/F05 và human acceptance riêng; 11 users không là ngưỡng thống kê đã chứng minh |
| BQ-001 | 2026-11-11 | Chọn GCS Parquet → BigQuery Load API thay vì Spark BigQuery connector vì repo chưa pin connector Dataproc-compatible | M3 | M1 pending | `configs/analytics.yaml`, `configs/project.yaml`, M3 roadmap | Selected; cloud validation/review pending |

ENV-001 chọn runtime theo dòng Python/Java/Spark của target Dataproc 2.2 để giảm lệch local/cloud; không cài runtime lên host. Thay baseline bằng PR cập nhật lock/Dockerfile, build và chạy lại checks; trước milestone có thể quay về phiên bản file/image đã kiểm tra. BigQuery load route và quyền cloud chưa được quyết định ở entry này.

## M1 cohort v4 declaration — 18/11/2026 (DATA-008)

Theo yêu cầu người dùng triển khai kế hoạch mở rộng sau delivery eval-only,
M1 khai báo trước scan: `configs/cohort_h02_v4.yaml`, modulo 2000/buckets
`[0,500,1000]`, 10x tỷ lệ v2, giữ đầy đủ history trong development window cũ.
Planning target khoảng 100 evaluation users; event bound 200k; giữ caps 100k
interactions/1M eval-user x item pairs, local[2]/driver setting 1g/shuffle 4,
chạy Spark serial. Không thay protocol/ML/scorer/default config hoặc attempts cũ.
Source base `6c77ea1`; namespace mới ngày 18/11. Đây là quyết định execution
theo phạm vi người dùng giao, không ghi thay M2/M3 acknowledgement hoặc quality
acceptance. [Policy, budget và commands](person1/ingestion/h02_v4_cohort_handoff.md).

## M1 resource adjustment v5 — 18/11/2026 (DATA-009)

V4 hoàn tất: 101.975 raw/6.236 users -> 101.889 Silver, 86 duplicates,
0 quarantine; 134 evaluation users, 35.305 interactions, 16.058 candidates
và 2.151.772 eval-only pairs vượt cap 1M. Trước model fit/metrics và v5
readiness, M1 khai báo retention `configs/cohort_h02_v5.yaml`: giữ residues
0–59 modulo 101 trên CSV full-history v4, tỷ lệ 60/101. Dùng sampler/Silver
cũ, giữ mọi event của retained users và catalog theo protocol; không nâng
caps hoặc lọc users theo labels/predictions. Giữ v4 cùng reports; không quét
lại nguồn. Target khoảng 100 users là planning, ưu tiên cap đã chốt; công bố
counts thực và holdout-informed sizing disclosure. Consumer quality review
vẫn riêng. [Results/lineage](person1/ingestion/h02_v4_results.md).

## M2 implementation update — 18/11/2026

ML-007: bổ sung config opt-in `configs/als_eval_only.yaml` cho direct comparison.
Train và factor validation giữ toàn bộ train population; ALS/popularity generate
cho toàn bộ frozen evaluation users. Giữ nguyên cap 100k train interactions và
1M pairs, tính scoring budget theo population đã chọn. Default/historical
`configs/als.yaml` tiếp tục all-train generation; serving/export từ chối mode
eval-only. MAP/Recall/coverage vẫn dùng evaluation users như evaluator hiện có.
Owner implementation: M2; M1 kiểm preflight/input, M3 review semantics/outputs.
[Contract và commands](ml/eval_only_generation.md). Đây là cập nhật code tương
thích ngược, không thay quyết định cohort lịch sử DATA-003–DATA-007 hoặc tự đóng
nghiệm thu cohort mới/F03/F05. Mục tiêu khoảng 100 users vẫn cần nhóm thống nhất.

## M1 H02 v5 data acceptance / H04 — 19/11/2026 (DATA-010)

Theo yêu cầu người dùng hoàn thành ưu tiên 1 sau H03 M2 và handoff M3, M1
chấp nhận v5 là cohort chính thức cho development comparison trong phạm vi
data: 60.983 raw = 60.925 Silver + 58 duplicates + 0 quarantine; Silver
manifest SHA-256 `db824408546b3c4b8d9cf2bc45b7ef17c0eaa524292c0876e32e4e39f91ad4a1`.
Giữ policy v4/v5, windows/weights/caps và source lịch sử; không chọn lại cohort
theo model metrics. 78 evaluation users/100 labels không là chứng minh
representativeness hoặc statistical adequacy; giữ holdout-informed sizing disclosure.

H03 execution và M3 H04 dùng source `9ed413c`, còn producer data giữ `6c77ea1`
cùng exact policy snapshots. M1 đã read-back H03 payload/model/metrics; M3
giao compact receipts independent refit `m3-h03-v5-rerun-20261119-02`/`01`,
comparison PASS, differences rỗng. M1 kiểm identity/count/metric consistency
của receipts, không nhận hoặc fit lại model/Parquet của chính lượt M3.
[M1 acknowledgement](person1/preparation/reproduction/h04_m1_acknowledgement_20261119.md)
và [review evidence](person1/evidence/h04-v5-review-20261119.json) là xác nhận
data của M1, không thay M2 ML acknowledgement hoặc đổi acceptance flags trong
config/receipts cũ. [H04](person1/preparation/reproduction/h04_draft.md) ghi
metric tolerance do M2 cung cấp và direct CLI path normalization tương thích
Windows. Nếu phát hiện lỗi correctness, ghi changes_requested và dùng attempt/
version mới; không overwrite artifacts. Phương pháp bổ sung cần evidence riêng.

## Additive history baseline — 19/11/2026 (SCOPE-002)

Người dùng giao M1 hoàn thành ưu tiên 2 sau baseline H03: Weighted User History +
Popularity, stage/config riêng. Đây là mở rộng được người dùng chỉ định so
với combined plan baseline-only, không sửa lại baseline đã freeze. M1 triển khai,
M2 review ML/chạy experiment, M3 review/tái lập. Không thêm ItemKNN, tuning,
cohort mới, serving hoặc final-test stage.

Chốt trước v5 smoke: rank train preferences giảm/raw product ID tăng; history
trước, global weighted-popularity fallback bỏ trùng; ordinal rank scores giữ
priority. Dùng nguyên preparation, frozen evaluation users/labels/catalog/K
và evaluator; giữ guards 100k interactions/1M conservative candidate pairs.
Không sửa code/config ALS/popularity/protocol hoặc receipts cũ. [Method and
handoff](ml/history_popularity.md) ghi công thức, workload scope, source bytes,
tests, direct CLI và read-back. M1 smoke không tự đóng M2 comparison/M3 F05;
nếu rollback thì bỏ dùng stage/config mới, giữ các output attempts làm lịch sử.

## M1 nhận H03 extension / cập nhật H04 — 20/11/2026 (DATA-011)

M1 đã nhận producer History + Popularity của M2, source `959b812`, run
`m2-history-popularity-v5-20261120`/`01`, dùng nguyên H03 preparation và
Silver v5. M1 kiểm 254 source files, 37 payload files mới, 484 H03 files và
read-back metrics/analysis ba methods PASS; không refit hoặc thay input/ML.
Tài liệu/evidence M2 được lấy từ publication `a61663e`, không dùng publication
SHA để relabel source của lượt chạy. [M1 follow-up](person1/evidence/h03-h04-history-review-20261120.json)
ghi nhận technical input/output acceptance của M1 và producer M2 hoàn thành.

M1 cũng đã nhận declaration accepted của M2 cho H04 baseline từ attachment
giữ tên `M2_ACK_DRAFT.txt`. Record mới giữ nhãn draft, scope supplied-receipt
review và phân biệt delivery do M2 báo với xác nhận nhận ACK của M3; không
chỉnh old manifests/config flags hoặc tự ghi toàn team acceptance. M1 data
ACK và M3 baseline refit đã có. [H04 extension](person1/preparation/reproduction/h04_history_popularity_20261120.md)
giữ riêng source `959b812`, hai overlays, exact CLIs và expectations. M3 còn
thực hiện replay/ACK phương pháp thêm; old baseline H04 và same-run comparator
control không đóng F05 mới. Không thêm tuning/ItemKNN/cloud/final test hoặc
sampler/scorer mới; nếu có lỗi data/path, ghi changes_requested và attempt mới.

Khi thêm một dòng, ghi cả lý do chọn, config/contract/version bị ảnh hưởng, cách kiểm tra và rollback nếu áp dụng. Chỉ đổi trạng thái sang accepted khi có review/evidence thực tế.

Các quyết định cần chốt đầu tiên: lịch/availability/budget; project/region/resource names; runtime/image/locks; BigQuery load route; contract v1/fixtures; analytics definitions; ML protocol/final-test sealing; serving version/fallback/retention.
## Acceptance update — 2026-11-19

| ID | Decision | Owner/reviewer | Evidence | Status |
|---|---|---|---|---|
| DATA-008 | H02 v5 Silver is the intended official development comparison input for H04: 60,925 Silver events, 58 duplicates removed and zero quarantine events. Reviewed manifest SHA: `db824408546b3c4b8d9cf2bc45b7ef17c0eaa524292c0876e32e4e39f91ad4a1`. | M1 accepted; M3 recorded | `artifacts/handoffs/M1_TO_M3_H04_20261119.md` | Data/cohort accepted; M2 ML/tolerance/ranking acceptance pending |

M1 acceptance does not by itself close the ML comparison or F05. H04
technical receipts remain unchanged; M2 must review the metrics, tolerance,
ranking equality and development-cohort disclosure before the comparison is
marked official.

## M3 independent replay of additional methods — 21/11/2026 (ML-008)

M3 independently replayed the History + Popularity and ItemKNN deliveries from
`handoff-20261121` in the pinned Docker runtime using the frozen H03 preparation
manifest. History read-back passed with MAP@10 `0.1863425925925926`, Recall@10
`0.34134615384615385`, coverage `0.03316052913836253`, and zero missing users.
ItemKNN read-back passed with MAP@10 `0.03463319088319089`, Recall@10
`0.1111111111111111`, coverage `0.033518055058991775`, and zero missing users;
all seven semantic tables matched the producer receipt within `1e-6`.

The ItemKNN delivery manifest listed 522 input files, but the receiver verified
484 and lacked 38 files from the referenced historical History overlay. The
missing files were not needed to execute the bounded M3 replay, so the technical
replay is PASS; handoff completeness is `changes_requested`/`pending_consumer_review`
until M2/M1 resend or explicitly account for those files. This decision does not
set `official_comparison=true`, alter the frozen cohort, or access final-test/cloud
resources. Evidence: `docs/ml/m3_additional_methods_replay_20261121.md` and
`docs/ml/evidence/m3_additional_methods_replay_20261121.json`.
## SCOPE-003 ? 20 November 2026: M2 LSO ItemKNN extension

User-authorized following M1 delegation. One fixed additive development model,
config `configs/item_knn.yaml`; [prospective specification and analysis plan](ml/item_knn_specification.md).
Freeze binary peer-only denominator-regularized cosine, lambda 10, late per-user/source
top-50, integer similarity quantization at 1e-9 and duplicate-free weighted-popularity
fallback. Preserve H03/protocol/population and historical attempts. M2 implements,
validates and publishes; M3 independent replay/ACK follows handoff. Roll back by
excluding the additive method, without deleting evidence. No cloud/final test/tuning.

## M3 corrected History delivery and canonical replay — 21 November 2026

M2 supplied the previously absent `m2-history-popularity-v5-20261120.zip`
overlay. Its sidecar SHA-256 matches
`56c0397ac0fbe3659ebb7ab03112151d6d9cef1e020f2e873980a60b34b1ccb2`, and all
38 URIs reported missing by the first ItemKNN receiver are present. M3 ran the
canonical History replay from the accepted H03 preparation manifest at source
`959b812c8c51551c9d0dd4928d03e70bb8e7449c`; persisted read-back and producer
comparison passed with no differences at tolerance `1e-6`.

This resolves the local delivery-integrity gap and supersedes the earlier
recovery-only boundary. It does not change `official_comparison` or
`consumer_acceptance`: M2 ML-semantics/tolerance review and team acceptance are
still required. No cloud or final-test access was used.

## E2-001 — completed preparation concurrency experiment and publication, 22 November 2026

The user authorized M2 to execute the optional E2 experiment with a frozen
profile and to publish the results for M3's report integration. M2 used unchanged
pipeline source `9ed413c5f6fa2120b9a5f8fa0b9d6d2b790a746e` and committed
measurement helpers at `ca0d2a02c569d4746b6e272c070dd866a4064538`. Both arms fixed
default parallelism 4, SQL shuffle partitions 4, AQE disabled, UTC and a 1 GiB
driver heap; only local task concurrency changed. The existing Balanced power
scheme was retained and disclosed, with background load/temperature limitations.

Two preflights and eight measured executions completed; every persisted output
table matched H03. Observed ratio-of-median speedups are 1.446× for the complete
stage call and 1.400× for the full Docker command. This is descriptive single-
laptop preparation evidence, not model tuning, final-test access, a new data
cohort or a scalability result. Keep receipt/stage-call/command timer scopes
separate; outside-stage share is not a serial fraction.

M2 integrated main before publication, preserved local work and kept historical
receipts unchanged. Raw outputs stay ignored. [Handoff](ml/e2_m2_to_m3_handoff_20261122.md)
and [evidence](ml/evidence/e2_preparation_threads_20261122.json) are ready for M3.
M3 report integration and separate ML/owner acceptance remain distinct. Rollback
is to omit the optional E2 subsection while retaining its source and evidence.

## M2-06 — accepted canonical additional-method replays, 23 November 2026

M2 accepts the ML correctness and supplied-receipt review for History
`m3-history-popularity-v5-rerun-20261121-07` / attempt `01`, source `959b812`,
and ItemKNN `m3-itemknn-v5-replay-20261121-04` / attempt `01`, source `c7a0158`.
The canonical commands/read-back/comparator resolve the earlier History delivery
review gap. M3 documentation commit `75585d9` was integrated before publication.

Both runs retain H03 preparation SHA
`a49cf4560fa80e207584fbca9ba88f3e6e395253395e3a1b6df48d1a97c76fdd`, 78 frozen
users, 100 labels, 11,188 candidates, K=10 and no missing users. Three History
and seven ItemKNN persisted tables, ranked arrays and per-user metrics match the
producer; direct independent reconstruction passes. Aggregate metrics agree at
absolute tolerance `1e-6`; comparator differences are empty and neither is a
same-run control.

The [published ACK](ml/evidence/m2_added_methods_acknowledgement_20261123.md) and
[machine-readable evidence](ml/evidence/m2_added_methods_acknowledgement_20261123.json)
record exact identities and review limits. This decision does not rewrite frozen
configs/receipts, change historical official/team flags, certify final report
wording or close F06. M1/M3 retain remaining owner/team closure and H05 work;
M3 report integration of E2 stays separate. Reopen this decision with a new
versioned review if concrete contradictory evidence appears; retain prior bytes.

## M2 narrative review — 24 November 2026: four methods and E2

M2 reviewed/corrected the current four-method manuscript and M3 report draft
against frozen outputs. All quality metrics, seen/unseen counts, six paired
bootstrap/Jaccard comparisons, examples and E2 summaries were independently
recomputed and matched. Original two-/three-method documents, model configs,
producer/M3 receipts and the E2 data/protocol/figures remain unchanged.

The report now contains exact half-open windows, complete method/metric
semantics and a separate E2 subsection. Interpretations are descriptive: no
recency/causality claim from weighted History, no diversity/discovery claim from
coverage, no family-level attribution from one ItemKNN variant, no significance
or equivalence inference from interval overlap, and no scaling/serial-fraction
claim from local timings. Historical validation counts and acceptance snapshots
are identified as such; M2-06 technical acceptance is already recorded.

[Review and handoff](ml/report_review_20261124.md) and
[numeric evidence](ml/evidence/report_review_20261124.json) record the checked
draft and its review scope. M2's ML narrative review is complete for this
revision; M1 data/environment review, slide synchronization, final team approval
and submission remain separate. Re-review affected claims after substantive
changes; retain prior evidence rather than relabelling old outputs.
