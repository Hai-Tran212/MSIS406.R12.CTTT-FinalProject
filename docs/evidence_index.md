# M3 Evidence Index

| Evidence | Owner | Status | Location |
|---|---|---|---|
| M2 v5 History + Popularity producer | M2 | complete; source `959b812`, run `m2-history-popularity-v5-20261120`, attempt `01`; M3 added-method replay pending | [H03 extension](ml/history_popularity_v5_20261120.md), [M2 evidence](ml/evidence/history_popularity_v5_20261120.json) |
| M1 receive/read-back and baseline owner-status follow-up — 20 November | M1 | PASS source/input identities, persisted metrics and three-method analysis; M2 baseline accepted declaration received from draft-labelled attachment | [M1 follow-up](person1/evidence/h03-h04-history-review-20261120.json) |
| H04 added-method replay | M1/M2 provide; M3 executes | inputs/commands/expected results ready; new M3 replay/ACK pending, not covered by baseline or same-run control | [Extension H04](person1/preparation/reproduction/h04_history_popularity_20261120.md) |

| Analytics fixture and boundary tests | M3 | complete | `tests/fixtures/test_silver_analytics_contract.py` |
| Silver readiness validator | M3 | complete | `src/analytics/silver_readiness.py` |
| Analytics contract/config validation | M3 | complete locally; pending M1 review | `src/analytics/contract.py`, `configs/analytics.yaml` |
| BigQuery route and load evidence | M3/M1 | route selected; cloud validation pending | `configs/analytics.yaml`, `docs/decision_log.md` |
| H02 v3 Silver/preparation consumer read-back | M3 | complete technical read-back; comparison cohort decision pending | `artifacts/handoffs/m2-h02-review-20261117-received-01/receiver/artifacts/m2-h02-development/receiver-review-attempt-01.json` |
| H02 v3 EDA/profile review | M3 | complete provisional review; 11 evaluation users / 15 eligible pairs limits conclusion | `artifacts/handoffs/m2-h02-review-20261117-received-01/receiver/artifacts/m2-h02-development/eda/attempt-01/profile.json` |
| H02 v3 ALS vs popularity development comparison | M2/M3 | completed provisional run; official comparison pending cohort decision | `artifacts/handoffs/m2-h02-review-20261117-received-01/receiver/artifacts/m3-h02-v3-comparison-20261117/run_id=m3-h02-v3-comparison-20261117/stage=als_development/attempt_id=01/manifest.json` |
| M3 consumer comparison review | M3 | complete provisional review; consumer acceptance and H04 pending | `artifacts/m3-h02-v3-review-20261117/run_id=m3-h02-v3-review-20261117/stage=m3_comparison_review/attempt_id=02/manifest.json` |
| M2 eval-only comparison delivery | M2/M3 | code and contract integrated; v5 direct comparison executed locally | `configs/als_eval_only.yaml`, `docs/ml/eval_only_generation.md`, commit `8362f81` |
| M3 eval-only reviewer compatibility | M3 | implemented; focused 47-test suite and full 365-test suite pass | `scripts/review_m3_comparison.py`, `tests/analytics/test_comparison_review.py` |
| H02 v3 eval-only readiness preflight | M3 | PASS technical preflight; not H03/model quality evidence | `artifacts/m3-h02-v3-eval-only-preflight-20261118.json` |
| H02 v5 expanded cohort | M1/M3 | reproduced locally from raw CSVs using fetched M1 policy; Silver/readiness/EDA pass; external ZIP not local | `configs/cohort_h02_v4.yaml`, `configs/cohort_h02_v5.yaml`, `artifacts/cohort-h02-v5-20261119/` |
| H03 v5 ALS vs popularity comparison | M2/M3 | completed provisional local run; official/consumer acceptance pending | `artifacts/m3-h02-v5-comparison-20261119/run_id=m3-h02-v5-comparison-20261119/stage=als_development/attempt_id=01/manifest.json` |
| M3 v5 consumer review | M3 | completed provisional read-back; H04/F05 pending | `artifacts/m3-h02-v5-review-20261119/run_id=m3-h02-v5-review-20261119/stage=m3_comparison_review/attempt_id=02/manifest.json` |
| Bounded raw source profile | M3 | complete bounded profile; representativeness/full-source scan pending | `artifacts/m3-source-profile-20261117/run_id=m3-source-profile-20261117/stage=source_profile/attempt_id=01/profile.json` |
| Serving emulator/read-back | M3/M2 | technical fixture read-back complete; real-data/Firestore acceptance pending | `artifacts/handoffs/m2-m3-received-20261113/receiver-readback-attempt-02.json` |
| H03 v5 handoff integrity and producer receipt | M2/M3 | PASS; source/payload hashes and declared metrics verified | `artifacts/handoffs/handoff-2026118/h03_v5_baseline_20261119.md`, `artifacts/handoffs/handoff-2026118/m2-h03-v5-20261119.zip` |
| M3 H04 independent refit | M3 | PASS; source SHA `9ed413c5f6fa2120b9a5f8fa0b9d6d2b790a746e`, run `m3-h03-v5-rerun-20261119-02`, attempt `01`, six commands and owner read-back completed | `artifacts/m3-h03-v5-rerun-20261119-02/commands.json`, `artifacts/m3-h03-v5-rerun-20261119-02/owner-readback.json` |
| H04 rerun comparison | M3 | PASS; source SHA `9ed413c5f6fa2120b9a5f8fa0b9d6d2b790a746e`, run `m3-h03-v5-rerun-20261119-02`, attempt `01`, tolerance `1e-6`, preparation semantics and ranked lists equal, no differences | `artifacts/m3-h03-v5-rerun-20261119-02/rerun-comparison.json` |
| F05 M3 baseline evidence/acknowledgement | M3 | baseline technical refit PASS; M1 data accepted; M2 accepted declaration received 20 November from draft-labelled attachment; added-method replay remains separate | `docs/ml/evidence/h04_m3_acknowledgement_20261119.md`, [current owner-status follow-up](person1/evidence/h03-h04-history-review-20261120.json) |
| M1 H02 v5/H04 data acceptance | M1 | accepted for data/cohort scope; H02 v5 Silver is the intended official development comparison input | `artifacts/handoffs/M1_TO_M3_H04_20261119.md`, Silver manifest SHA `db824408546b3c4b8d9cf2bc45b7ef17c0eaa524292c0876e32e4e39f91ad4a1` |
| M3 rehearsal script and submission checklist | M3 | ready for team rehearsal; live rehearsal/submission confirmation pending | `docs/ml/m3_rehearsal_script_20261119.md`, `docs/ml/m3_submission_checklist_20261119.md` |
| M3 final evidence package | M3 | 21 November four-method technical package ready; owner review/rehearsal/submission pending; excludes raw/model/credential payloads | `artifacts/handoffs/m3-final-package-20261121/package-manifest.json` |
| M3 owner review handoff | M3; M2 reviewed 23 November | M2-06 accepted canonical History 07 and ItemKNN 04; remaining owner/team closure tracked separately | [Owner handoff](ml/m3_owner_review_handoff_20261121.md), [M2 ACK](ml/evidence/m2_added_methods_acknowledgement_20261123.md) |
| M3 four-method report draft | M3 draft; M2 ML narrative reviewed 24 November | Four methods and E2 integrated; independent numeric/claim review complete for this draft, M1/team/final review separate | [Revised report](ml/m3_report_draft_20261119.md), [review](ml/report_review_20261124.md), [numeric checks](ml/evidence/report_review_20261124.json) |
| M3 four-method slides and rehearsal script | M3 | Updated with four-method metrics and persisted-receipt fallback; live rehearsal pending | `docs/ml/m3_slides_outline_20261119.md`, `docs/ml/m3_rehearsal_script_20261119.md` |
| M3 recovered four-method persisted analysis | M3 | PASS technical analysis from existing manifests; original M2 delivery/owner acceptance remains separate | `docs/ml/evidence/m3_four_method_analysis_recovery_20261121.json`, `artifacts/m3-four-method-analysis-recovery-20261121-01.json` |
| M3 bounded data/environment profile | M3 | PASS technical reconciliation; M1 H02 v5 data/cohort acceptance already recorded | `docs/ml/evidence/m3_data_environment_review_20261121.json`, `artifacts/m3-data-environment-review-20261121-01/profile.json` |
| M3 independent replay — History + Popularity | M3 execution; M2 accepted 23 November | Canonical 07/01, source `959b812`: 3/3 tables and ranked lists equal, 78 users, 100 labels, 11,188 candidates, K=10; ML owner review accepted, team closure separate | [Replay report](ml/m3_additional_methods_replay_20261121.md), [M2 ACK and manifest hashes](ml/evidence/m2_added_methods_acknowledgement_20261123.json), `artifacts/m3-history-popularity-v5-rerun-20261121-07/rerun-comparison.json` |
| M3 independent replay — ItemKNN | M3 execution; M2 accepted 23 November | 04/01, source `c7a0158`: 7/7 tables and independent reconstruction pass; M2 ML accepted, corrected-overlay closure preserved, team closure separate | [Replay report](ml/m3_additional_methods_replay_20261121.md), [M2 ACK and manifest hashes](ml/evidence/m2_added_methods_acknowledgement_20261123.json), `artifacts/m3-itemknn-v5-replay-20261121-04/rerun-comparison.json` |

Every real-data row must add the reviewed commit SHA, run ID, attempt ID,
manifest URI, command and validator output. Fixture success is not real-data
or cloud-scale evidence.

## E2 preparation concurrency — 22 November 2026

| Evidence | Owner | Status | Location |
|---|---|---|---|
| Fixed H02 v5 preparation, local task concurrency 1 vs 2 | M2 producer/reviewer; M3 final report/slides | Completed: two excluded preflights + eight measured runs; all 50 output tables equal H03; stage-call speedup 1.446×, command-wall speedup 1.400×; integrated into ML report draft 24 November, slide/final-team review separate | [M2 → M3 handoff](ml/e2_m2_to_m3_handoff_20261122.md), [English results](ml/e2_preparation_results_20261122.md), [per-run evidence](ml/evidence/e2_preparation_threads_20261122.json), [narrative review](ml/report_review_20261124.md) |

## Additive ItemKNN evidence — 20 November 2026

| Evidence | Owner | Status | Location |
|---|---|---|---|
| M2 LSO ItemKNN and four-method comparison | M2 producer; M3 replay; M2 owner accepted | Producer, separate reconstruction/read-back and M3 independent replay PASS; M2-06 accepted 23 November, team/report closure separate | [H04](ml/item_knn_v5_20261120.md), [producer evidence](ml/evidence/item_knn_v5_20261120.json), [M2 owner ACK](ml/evidence/m2_added_methods_acknowledgement_20261123.md) |
