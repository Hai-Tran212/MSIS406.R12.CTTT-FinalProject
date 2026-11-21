# M3 Phase Roadmap — Evidence, Reproduction, Report

**Snapshot:** 17/11/2026, Asia/Saigon
**Owner:** M3
**Authority:** `Final_Project_Combined_Plan_2026-11-29.md` và
`MEMBER_3_EVIDENCE_REPORT_REPRODUCTION.md`.
**Deadline:** 29/11/2026. Evidence kỹ thuật chốt 22/11; report/slides chốt
26/11; rehearsal 27–28/11.

## 1. Kết luận ngắn

M3 đã có nền tảng analytics/serving local, đã kiểm kỹ thuật H02 v3, chạy được
comparison development bằng code hiện có và tạo consumer review outputs. Trạng
thái thực tế hiện tại là **M3-01 đang làm, M3-02 đã có review kỹ thuật,
M3-03/M3-04 đã có kết quả provisional, còn decision chính thức và H04/F05 vẫn
pending**.

Không được gọi các fixture, marker rehearsal, producer verification hoặc code
đã tồn tại là consumer acceptance, real-data baseline, independent rerun hay
end-to-end completion.

## 2. Trạng thái theo task M3

| Task | Trạng thái thực tế | Bằng chứng / điều còn thiếu |
|---|---|---|
| **M3-01 — report/evidence skeleton** | **Đang làm** | Có `docs/evidence_index.md`, nhưng chưa có report tiếng Anh hoàn chỉnh và chưa có bộ claim/figure gắn với kết quả thật. Roadmap này bổ sung control plan; cần M1/M2 xác nhận phần của họ. |
| **M3-02 — profile/subset review** | **Technical review complete; decision pending** | H02 packet đã được kiểm checksum, Silver/preparation manifest và independent read-back. V3 có 8.412 events, 567 users, 45 ngày, 11 evaluation users, 15 eligible pairs; có 9 cold users, 11 cold items, 14 raw label users bị loại. Đã ghi EDA/profile và limitations; chưa chốt v3 là cohort comparison chính. |
| **M3-03 — baseline/fairness review** | **Provisional complete; official pending** | Đã chạy ALS + popularity trên H02 v3, cùng K=10, 2.380 candidates, 410 generated users, 11 evaluation users, missing=0; M3 consumer review kiểm population/metrics/read-back. Kết quả chưa phải H03 chính thức vì cohort chưa được chốt. |
| **M3-04 — bảng/hình và analysis** | **Provisional output complete** | Đã tạo CSV metrics, Markdown report và 5 raw-ID top-K examples. Bảng dùng MAP@10/Recall@10 chính, coverage@10 phụ; report giữ rõ sample-size/runtime/final-test limitations. |
| **M3-05 — independent rerun** | **Partial technical run; F05 pending** | M3 đã tự chạy direct CLI và consumer read-back trên packet đã nhận, nhưng đây chưa phải H04 independent rerun từ bundle chính thức. `consumer_acceptance=pending`; cần source/config/input bundle và decision cohort mới để đóng F05. |
| **M3-06 — technical evidence freeze** | **In progress** | Đã có review manifest/checksums và cập nhật evidence index; chưa freeze vì cohort comparison chính thức, H04 và owner acceptance còn pending. |
| **M3-07 — English report** | **Chưa bắt đầu** | Chưa thấy report final/draft trong checkout. Bắt đầu ngay khi có số liệu H03; không để placeholder đến 26/11. |
| **M3-08 — slides/demo fallback** | **Chưa bắt đầu** | Chưa thấy slide deck. Demo chỉ cần command/output/top-K thật hoặc log dự phòng; không cần dựng backend/UI mới. |
| **M3-09 — rehearsal/package/submit** | **Chưa bắt đầu** | Cần hai lượt 15 phút + 5 phút Q&A, gói cuối sẵn 28/11 và lưu xác nhận nộp theo kênh/giờ chính thức. |

## 3. Những gì M3 đã có thật

- Analytics contract/config, RFM/funnel và Silver-readiness validator trong
  `src/analytics/`, `configs/analytics.yaml` và `scripts/run_analytics.py`.
- Serving schema, same-version popularity fallback, MemoryStore, activation,
  rollback và bounded M2-export rehearsal trong `src/serving/`.
- Fixture/contract/read-back tests cho analytics và serving.
- M1 producer evidence cho Silver và cohort development; đây là input để M3
  review, chưa phải M3 consumer acceptance.

Các kết quả kiểm tra local đã chạy trong snapshot này:

- Docker M3 subset trước khi bổ sung consumer review: **19 passed**.
- M3 consumer review lint/unit: **Black pass, Flake8 pass, 8 passed**.
- Docker full suite sau thay đổi: **352 passed, 2 warnings** trong 506.61 giây.
- Host Python không được dùng làm evidence vì thiếu dependency `google.cloud`;
  runtime chuẩn của repo là Docker.
- `verify.ps1 -Scope analytics` hiện **fail trước pytest** do các file plan mới
  link tới `README.md` như thể chúng nằm ở repo root. Đây là lỗi link tài liệu
  cần sửa trong plan/đợt docs riêng, không phải bằng chứng analytics pass.
- `docs/decision_log.md` đang `UU` với conflict markers; không tự resolve trong
  roadmap này.

H02 packet mới (`artifacts/handoffs/m2-h02-review-20261117.zip`) đã được xác
nhận độc lập trong attempt
`artifacts/handoffs/m2-h02-review-20261117-received-01/receiver/`:

- Outer SHA-256 khớp file `.sha256`:
  `7c0250bb3c94455a6cff352fd28eee82cc4fcf0d7b6dbebe54680340a5a48cf1`.
- Silver manifest validator: **PASS**.
- Preparation manifest validator: **PASS**.
- Fresh Spark read-back: **PASS** cho 5 bảng, mappings, labels, frozen
  evaluation population và train weights.
- Packet tự xác nhận `model_trained=false`, `h03_complete=false` và
  `m3_f05_complete=false`; vì vậy chỉ được dùng cho M3-02, data/methods và
  limitations, không dùng làm model-result evidence.

Comparison và consumer-review outputs được tạo trong attempt mới:

- Comparison receipt:
  `artifacts/handoffs/m2-h02-review-20261117-received-01/receiver/artifacts/m3-h02-v3-comparison-20261117/run_id=m3-h02-v3-comparison-20261117/stage=als_development/attempt_id=01/manifest.json`.
- M3 review receipt:
  `artifacts/m3-h02-v3-review-20261117/run_id=m3-h02-v3-review-20261117/stage=m3_comparison_review/attempt_id=02/manifest.json`.
- Report/table/examples: cùng thư mục review, lần lượt là `review.md`,
  `comparison_summary.csv` và `top_k_examples.json`.
- Kết quả provisional: ALS MAP@10 `0.293290`, Recall@10 `0.363636`,
  Coverage@10 `0.036555`; Popularity MAP@10 `0.049784`, Recall@10
  `0.212121`, Coverage@10 `0.004202`. Chênh lệch ALS − Popularity lần lượt
  là `+0.243506`, `+0.151515`, `+0.032353`.
- Mọi output review đã được đọc lại và checksum khớp manifest; kết quả vẫn có
  `official_comparison=false`, `consumer_acceptance=pending`.

Các lane có thể tự tiếp tục từ input/code hiện có:

- Bounded source profile đã chạy trên 10.000 records đầu của mỗi raw CSV bằng
  `src/ingestion/profile_input.py`; output có đủ hai tháng và event types,
  nhưng giữ đúng cảnh báo sample prefix, missing category/brand và không claim
  representativeness. Output: `artifacts/m3-source-profile-20261117/.../profile.json`.
- Serving fixture handoff đã được kiểm inventory bằng đúng runtime snapshot:
  50 files PASS; attempt read-back mới PASS cho 3 known users và unknown-user
  same-version fallback. Đây vẫn là synthetic MemoryStore, chưa phải Firestore
  hay real-data acceptance: `artifacts/handoffs/m2-m3-received-20261113/receiver-readback-attempt-02.json`.
- Raw cohort mới vẫn có thể tạo bằng `src/ingestion/build_samples.py --mode cohort`,
  sau đó nối `models.prepare_training_data` → `models.run_als`; chưa chạy full
  source vì cohort policy/generation scope chưa được team chốt.

## 4. Roadmap thực thi đến deadline

### Giai đoạn A — 17–18/11: đóng input và review scope

1. M3 lập danh sách claim cần chứng minh cho dataset, 5V, temporal split,
   metrics, workload và limitations; mọi ô chưa có số liệu ghi `pending`.
2. Nhận/kiểm H02 trên đúng archive hoặc manifest: input identity, study window,
   cohort policy, Silver counts, duplicate/quarantine, train/holdout coverage và
   giới hạn 1 evaluation user.
3. Nhận H01/H03 từ M2: protocol version, K, metrics, populations, missing/cold
   policy, exact outputs, timing và source/config identities.
4. Gửi acknowledgement hoặc blocker cụ thể cho M1/M2; không tự sửa code owner.

**Gate A:** M3 biết chính xác input nào được phép dùng và có thể truy ngược mọi
claim về manifest/config/source. Nếu chưa đạt, chỉ viết methodology và
limitations, chưa viết model conclusion.

### Giai đoạn B — 19–20/11: kiểm baseline và đóng H04

1. Đối chiếu ALS/popularity trên cùng labels, candidates, K, evaluation users
   và denominator; missing predictions phải ở lại population và đóng góp zero.
2. Kiểm prediction/mapping read-back, raw-ID top-K, distinct ordered ranks,
   cold/excluded counts và model-version identity.
3. Tạo bảng kết quả và bảng workload/runtime từ đúng run; không dùng
   `run_als.duration_seconds` như timer riêng cho cả hai model.
4. Chỉ nhận H04 khi có commands trực tiếp, working directory/mounts,
   dependencies/runtime, code/config/package checksums, expected counts và
   tolerance.

**Gate B:** có baseline thật hoặc có blocker được ghi nhận rõ. E2 benchmark
`local[1]`/`local[2]` bị bỏ nếu F01–F04, rerun command hoặc draft report chưa
ổn định.

### Giai đoạn C — 21–22/11: independent rerun và technical freeze

1. M3 chạy từ thư mục/môi trường độc lập bằng direct CLIs được bàn giao;
   không dùng fixture-only để đóng F05.
2. Ghi exact command, code/config/input identity, counts, metrics, read-back,
   logs và sai khác. Lỗi data trả M1; lỗi ML/evaluator/config trả M2.
3. Chốt evidence index H05: source → config → input manifest → output/receipt →
   claim; ghi rõ accepted, pending, limitation và owner.

**Gate C:** F01–F05 có evidence thật, hoặc report ghi blocker/giới hạn trung
thực và không trình bày như full-source, cloud, final-test hay scalability.

### Giai đoạn D — 23–26/11: report và slides

1. Ghép report tiếng Anh: problem, source/subset/5V, methods/environment,
   experiment design, results, discussion, reproducibility, limitations,
   conclusion và references.
2. Mọi figure/table có source và run identity; M1 viết/duyệt data/environment,
   M2 viết/duyệt method/protocol/results ML, M3 giữ tính nhất quán.
3. Làm slides 15 phút, top-K/metrics từ output thật; chuẩn bị demo/log fallback.
4. Review chéo và loại mọi placeholder trước 26/11.

### Giai đoạn E — 27–29/11: rehearsal và đóng gói

1. Rehearsal lần 1 ngày 27/11, lần 2 ngày 28/11; mỗi lần 15 phút trình bày +
   5 phút Q&A, tất cả thành viên nói tiếng Anh.
2. Kiểm code/config/artifact identities, không có secrets/raw data/model lớn
   trong Git; đóng gói sẵn 28/11.
3. Nộp theo giờ/kênh chính thức trước 29/11 và lưu xác nhận; không phát triển
   tính năng mới trong ngày nộp.

## 5. Blocker hiện tại và cách xử lý

| Blocker | Ảnh hưởng | Hành động đúng |
|---|---|---|
| H03 baseline chính thức chưa có trong evidence | Chưa thể đóng kết luận model/frozen result | Output provisional đã có nhưng M2/M1/team chưa chốt v3 là cohort chính; cần decision và exact receipt mới nếu đổi cohort. |
| H04 reproduction bundle/consumer acknowledgement pending | Chưa thể đóng F05 | M1/M2 giao package, commands, inputs và expected results; M3 chạy độc lập và ghi read-back. |
| H02 v3 có 11 evaluation users / 15 eligible pairs | Có thể tính metric nhưng kết luận dễ bị chi phối; M2 đề nghị chưa chốt v3 cho comparison chính | M3 dùng v3 để review coverage/skew/limitations; M1/M2 phải chốt cohort criteria và generation scope trước fit. |
| Cohort có 1 evaluation user | Không đủ cho kết luận chất lượng/đại diện | Báo là readiness smoke/limitation; không phóng đại thành evaluation mạnh. |
| Plan links đang hỏng trong `localplan/` | `verify.ps1 -Scope analytics` dừng ở repo check | Sửa link docs trong một thay đổi docs riêng; không trộn với claim ML. |
| `docs/decision_log.md` conflict cũ | Đã được resolve trong merge/cherry-pick; tiếp tục review các decision mới theo owner | Không còn là blocker của nhánh M3; các quyết định cohort/acceptance vẫn thuộc team owner. |

## 6. Definition of done của M3

- [ ] H02/H03/H04 có input/output/config/source identities được M3 kiểm.
- [ ] M3-01–M3-06 có evidence thật hoặc blocker/limitation được ghi rõ.
- [ ] Independent rerun do M3 thực hiện, không phải screenshot/fixture marker.
- [ ] Report/slides tiếng Anh không placeholder; mỗi claim có nguồn.
- [ ] Không claim cloud, full-source, final-test, production serving hoặc
  scalability nếu chưa có bằng chứng tương ứng.
- [ ] Hai rehearsal hoàn tất, gói cuối sẵn 28/11, xác nhận nộp được lưu trước
  deadline 29/11.

## 7. Việc cần làm ngay tiếp theo

1. Gửi M1/M2 review H02 v3 cùng bảng provisional, yêu cầu chốt cohort,
   generation scope và việc có dùng v3 làm comparison chính hay không.
2. Giữ report/slides ở trạng thái provisional; không bỏ limitation 11 users /
   15 pairs và không nâng `official_comparison` thành true.
3. Nếu cohort mới được chốt, chạy lại preparation/comparison bằng attempt mới;
   sau đó thực hiện H04 independent rerun và chốt technical evidence.

## 8. Snapshot update — 18/11/2026

This is the current M3 execution record after reviewing
`artifacts/handoffs/handoff-2026118/` and integrating the M2 delivery commit.

### Completed in this continuation

- Resolved and completed the cherry-pick of M2 eval-only generation at commit
  `8362f81`. The delivery adds `configs/als_eval_only.yaml`, bounded readiness
  checks, generation-scope guards, serving rejection for eval-only output, and
  regression tests.
- Updated `scripts/review_m3_comparison.py` so historical manifests without a
  scope retain `all_train_users` semantics, explicit eval-only manifests are
  accepted, and model-specific missing prediction counts do not invalidate a
  comparison scope. The reviewer keeps one frozen evaluation denominator and
  reports generated/missing users separately for ALS and popularity.
- Added a regression test for unequal model-specific missing counts in
  `tests/analytics/test_comparison_review.py`.
- Confirmed the new handoff contains M2 code/contract documents but no H02 v5
  zip, Silver manifest, comparison outputs, or source checksum in this local
  checkout. The subsequent remote-branch audit found the exact M1 v4/v5
  policies and the original raw CSVs locally, so the cohort was reproduced
  without relying on the missing external ZIP.
- Added the shared M1 policy files `configs/cohort_h02_v4.yaml` and
  `configs/cohort_h02_v5.yaml`, plus the bounded Silver profile script that was
  present on the M1 delivery branch but missing from this M3 checkout.
- Reproduced v4/v5, validated Silver v5, ran eval-only readiness, prepared the
  ML tables, executed ALS/popularity comparison, profiled Silver, and completed
  the M3 consumer review in fresh 19/11 namespaces.

### Current M3 status

| Area | Status on 18/11 | Evidence / next gate |
|---|---|---|
| Analytics and serving local foundation | Complete locally | Existing analytics/serving tests and prior M3 handoff; cloud and consumer acceptance remain separate. |
| H02 v3 data/profile/read-back | Technical review complete; provisional only | Existing receiver packet, profile, and M3 review outputs. |
| H02 v3 ALS/popularity result | Provisional complete; official decision pending | `official_comparison=false`, `consumer_acceptance=pending`. |
| Eval-only implementation/reviewer support | Integrated and verified | Commit `8362f81`; focused 47 tests and full 365 tests pass in pinned Docker runtime. |
| H02 v3 eval-only preflight | Technical preflight complete; not H03 | `artifacts/m3-h02-v3-eval-only-preflight-20261118.json`: 11 users, 26,180 eval-only pairs, ALS-ready, serving blocked by design. |
| H02 v5 data/preparation/readiness | Technical complete locally | V5 Silver/readiness/EDA pass with exact handoff counts; producer ZIP/source package identity is not locally received. |
| H03 v5 ALS/popularity comparison | Provisional complete; official acceptance pending | `generation_scope=evaluation_users`, 78 users, 872,664 pairs; M3 review output exists. |
| H04 independent rerun/F05 | Pending | Need M2 original H03 receipt/expected metrics/tolerance and team acknowledgement; current run is provisional local evidence. |
| Report/slides/rehearsal | Pending | Start from provisional evidence; replace numbers only after H03/H04 acceptance. |

### Verification record for this snapshot

- `python -m py_compile scripts/review_m3_comparison.py tests/analytics/test_comparison_review.py`: PASS.
- Reviewer scope logic with an isolated dependency stub: PASS, including legacy
  all-train default, explicit eval-only scope, and unequal missing counts.
- `git diff --check`: PASS.
- Docker lint: Black and Flake8 PASS for the changed reviewer files.
- Docker focused suite: **47 passed**.
- Docker full suite: **365 passed, 2 warnings** in 483.79 seconds.
- H02 v3 eval-only readiness preflight: PASS with `generation_scope=evaluation_users`,
  11 generation users, 26,180 scoring pairs, 975,800 all-train comparison pairs,
  `ready_for_current_als=true`, and `ready_for_current_local_pipeline=false`.
- H02 v4 extraction: PASS with 101,975 selected events and 6,236 users.
- H02 v5 retention: PASS with 60,983 selected events and 3,693 users.
- H02 v5 Silver: PASS with 60,925 Silver events, 58 duplicates removed, and
  zero quarantine events; manifest validator PASS.
- H02 v5 readiness: PASS with 78 evaluation users, 100 eligible pairs,
  872,664 eval-only scoring pairs, 2,697 train users, and 11,188 candidate
  items; all-train 30,174,036 pairs is correctly blocked.
- H02 v5 preparation: PASS with 21,331 train interactions and 38,140/22,785
  train/holdout events.
- H03 v5 direct ALS/popularity run: comparison receipt validation PASS; M3
  consumer review PASS with 78/78 generated users, missing=0, and equal frozen
  evaluation populations. ALS MAP@10 `0.112444`; popularity MAP@10 `0.100631`.
- H02 v5 EDA profile: PASS in `eda/attempt-03`, using the formatted profile
  script and current source identity.
- Spark emitted the expected native Hadoop and unpartitioned-window warnings;
  they did not fail the preflight. This is technical readiness evidence only,
  not model fit, H03 quality, serving acceptance, or final-test evidence.

### Next executable steps

1. Send the v5 input/preparation/comparison/review paths and metrics to M1/M2;
   request acknowledgement against M1's original v5 package identities.
2. Obtain M2's original H03 expected metrics/tolerance and exact runtime/input
   receipt, then perform H04 independent rerun and record any differences.
3. Keep `official_comparison=false` and `consumer_acceptance=pending` until
   M1/M2/team acceptance is recorded; then update the English report/slides and
   begin rehearsal packaging.

## 9. Snapshot update — 19/11/2026: H03/H04/F05

The H03 v5 handoff added under `artifacts/handoffs/handoff-2026118/` is now
reviewed. The ZIP checksum matched its sidecar, and the immutable receiver
verification passed for 239 source files and 483 payload files.

### Completed in this continuation

- Verified the producer H03 v5 declaration and received metrics: ALS MAP@10
  `0.1124440374`, Recall@10 `0.2446581197`, Coverage@10 `0.0151948516`;
  weighted popularity MAP@10 `0.1006308506`, Recall@10 `0.2478632479`,
  Coverage@10 `0.0008938148`; both models have zero missing prediction users.
- Ran the H04 refit from a fresh Git archive at source SHA
  `9ed413c5f6fa2120b9a5f8fa0b9d6d2b790a746e` with the received data overlay.
  Preparation, ALS refit, owner read-back and comparison all returned exit code
  0 in Docker Python `3.11.14` / Spark `3.5.3`.
- Confirmed semantic equality of preparation, exact counts, persisted
  prediction read-back, top-K list equality and metric equality within absolute
  tolerance `1e-6`; comparator differences are empty.
- Copied the verified H04 evidence bundle to
  `artifacts/m3-h03-v5-rerun-20261119-02/` and checked key manifest/receipt
  hashes against the independent receiver output.
- Added the M3 acknowledgement at
  `docs/ml/evidence/h04_m3_acknowledgement_20261119.md` and indexed it in
  `docs/evidence_index.md`.
- Added an English report draft and presentation outline based on the verified
  receipts: `docs/ml/m3_report_draft_20261119.md` and
  `docs/ml/m3_slides_outline_20261119.md`.

### Current status after H04

| Area | Status | Remaining gate |
|---|---|---|
| H03 v5 consumer review | Technical PASS | Keep official comparison false until team decision |
| H04 independent refit | Technical PASS | None for the local rerun; preserve receipts |
| F05 evidence/acknowledgement | M3 acknowledgement complete; technical evidence complete | M1/M2/team acceptance still pending in the handoff protocol |
| English report/slides | Draft complete | Freeze numbers after M1/M2/team acceptance; retain limitations |
| Firestore/BigQuery/cloud/final-test | Pending/out of scope | No cloud or final-test claim is supported by this run |

F05 is therefore no longer blocked on missing code or missing input. The only
remaining pending item is external acceptance/acknowledgement by the other
owners; no further M3 computation is required for the H04 technical gate.

## 10. Snapshot update — M1 acknowledgement received

M1 has now accepted the H02 v5 data/cohort scope for the H04 run. The accepted
Silver manifest SHA is
`db824408546b3c4b8d9cf2bc45b7ef17c0eaa524292c0876e32e4e39f91ad4a1`, with
60,925 Silver events, 58 duplicates and zero quarantine events. The acceptance
is recorded in `artifacts/handoffs/M1_TO_M3_H04_20261119.md`.

### Updated gate status

| Gate | Status | Next action |
|---|---|---|
| M1 data/cohort acceptance | Accepted | No rerun required; retain manifest identity |
| M3 H04 technical evidence | Passed | No computation pending |
| M2 ML/tolerance/ranking acceptance | Pending | M2 must review H04 receipts and acknowledge or request changes |
| History baseline | Pending external input | M1 code/input and M2 run are not present in the new handoff; do not fabricate a result |
| Official comparison / final F05 closure | Pending | Set acceptance flags only after M2/team acknowledgement |

The checksum typo identified by M1 was corrected in the tracked acknowledgement
and in the M3-to-M1/M2 handoff copy. No H04 receipts were modified.

## 11. Snapshot update — M3-09 preparation

The remaining M3-owned preparation work is now complete:

- Added the English rehearsal script with a 15-minute run of show, five-minute
  Q&A bank and persisted-receipt demo fallback at
  `docs/ml/m3_rehearsal_script_20261119.md`.
- Added the submission checklist at
  `docs/ml/m3_submission_checklist_20261119.md`.
- Created the evidence-only package at
  `artifacts/handoffs/m3-final-package-20261119/` with a hash manifest. It is
  ready for owner review and team rehearsal and intentionally excludes raw
  data, model factors, Parquet payloads and credentials.

The only remaining M3-09 items require external coordination: M2 acceptance,
two live team rehearsals, confirmation of the official submission channel/time
and saving the submission confirmation. M3 has no further local implementation
or evidence computation to perform for these gates.

## 12. Snapshot update — handoff-20261121 replay

The new handoff was pulled into the M3 branch by fast-forwarding `origin/main`
to `f06ccb2`. M3 then completed the available additional-method work without
waiting for another member:

| Work item | Current status | Evidence / remaining action |
|---|---|---|
| History + Popularity independent replay | **Technical PASS** | Run `m3-history-popularity-v5-replay-20261121-01`, read-back PASS, 78 users, zero missing predictions, metrics match persisted output |
| ItemKNN independent replay | **Technical PASS** | Run `m3-itemknn-v5-replay-20261121-04`, read-back PASS, seven-table comparison PASS at `1e-6`, no differences |
| Handoff completeness | **Changes requested / pending consumer review** | 38 of 522 declared ItemKNN input files are absent; all are from the referenced prior History overlay. M3 created a separate recovery run, but original M2 files/hashes are still not restored |
| Official comparison / team acceptance | **Pending** | Keep `official_comparison=false` and `pending_consumer_review`; do not treat local replay as final-test or cloud evidence |
| Report/evidence update | **Completed for this replay** | `docs/ml/m3_additional_methods_replay_20261121.md`, evidence JSON, decision log and evidence index updated |

### Current M3 completion boundary

M3-owned technical replay, read-back and evidence recording for the received
History + Popularity and ItemKNN artifacts are complete. A separate recovery
run also provides usable History + Popularity output when the original overlay
is absent, but it is not relabelled as M2's receipt. Remaining work is
coordination/review: M2/M1 must resolve the 38-file delivery gap, M2 must
acknowledge ML semantics/tolerance, and the team must complete rehearsal and
submission confirmation. No additional local model computation is justified
until that review changes the acceptance state or supplies a corrected handoff.

## 13. Snapshot update — local M3 deliverables completed

The work that did not require another owner's response is now prepared:

- Updated the English report for all four methods and the exact replay limits.
- Updated the 10-slide outline with four-method metrics and persisted-receipt demo fallback.
- Refreshed the submission checklist for the 21 November state.
- Created `docs/ml/m3_owner_review_handoff_20261121.md` with explicit M1/M2 actions.
- Created `artifacts/handoffs/m3-final-package-20261121/` containing the report,
  slides, checklist, rehearsal script, replay receipts, recovery note and hash manifest.

The only remaining items are owner/team gates: M1/M2 review, resolution or
accounting for the 38-file overlay gap, official acceptance flags, live
rehearsals, submission-channel confirmation and saved submission evidence.

## 14. Dependency audit — code-backed inputs recovered

The two previously reported dependencies were rechecked against available code
and receipts:

- `src/models/compare_four_methods.py` exists in the received M2 source at
  `c7a0158` and was run in Docker. It produced
  `artifacts/m3-four-method-analysis-recovery-20261121-01.json` with PASS status,
  four persisted method metrics, 78 users, 30 seen-label pairs and 70
  unseen-label pairs.
- `scripts/profile_development_silver.py` exists and was run against the
  received H02 v5 Silver manifest. It profiled all 60,925 Silver events and
  reconciled 38,140 train events plus 22,785 holdout events. The technical
  profile matches the preparation counts.
- M1 data/cohort acceptance is not actually missing: it is already recorded as
  `status: accepted` in `artifacts/handoffs/M1_TO_M3_H04_20261119.md`.

Therefore no M3 computation is pending for the H03 data/environment review or
four-method persisted analysis. The only unresolved handoff item is whether
M1/M2 will resend or explicitly account for the original 38 History-overlay
files; M3 recovery outputs cannot be relabelled as those original files.

## 15. Snapshot update — corrected History overlay and canonical replay

The M2 History overlay was added to `handoff-20261121` after the previous
dependency audit. M3 verified the sidecar SHA-256 and matched all 38 URIs
reported missing by the first ItemKNN receiver. The corrected package contains
37 new payload files plus its handoff manifest, while the consolidated delivery
declaration covers 254 source files and 484 H03 files.

M3 then executed a fresh canonical History replay:

- run: `m3-history-popularity-v5-rerun-20261121-07`, attempt `01`;
- source: `959b812c8c51551c9d0dd4928d03e70bb8e7449c`;
- H03 preparation manifest:
  `a49cf4560fa80e207584fbca9ba88f3e6e395253395e3a1b6df48d1a97c76fdd`;
- overlay SHA-256:
  `56c0397ac0fbe3659ebb7ab03112151d6d9cef1e020f2e873980a60b34b1ccb2`;
- development population: 78 users, 100 labels, 11,188 candidates, `K=10`;
- MAP@10 `0.1863425925925926`, Recall@10 `0.34134615384615385`,
  coverage@10 `0.03316052913836253`, missing users `0`;
- persisted read-back: PASS;
- producer comparator: PASS, differences `[]`, tolerance `1e-6`,
  `same_run_control=false`.

### Updated gate status

| Gate | Status | Remaining action |
|---|---|---|
| M1 H02 v5 data/cohort acceptance | Accepted | No data/cohort rerun requested |
| M3 History + Popularity canonical replay | Passed | None locally |
| M3 ItemKNN replay and seven-table comparison | Passed | None locally |
| Corrected 522-input delivery | Passed locally | Preserve corrected ZIP/checksum |
| M2 ML/tolerance/ranking acceptance | Pending owner review | M2 acknowledge metrics, denominator, tolerance and semantics |
| Official comparison / final F05 closure | Pending team acceptance | Keep flags unchanged until review is recorded |
| Report/slides/rehearsal/submission | Prepared, live gates pending | Complete team rehearsal and save submission confirmation |

The prior recovery run remains historical evidence and is superseded by the
canonical replay. No cloud, final-test or production-serving claim is supported
by this work.
