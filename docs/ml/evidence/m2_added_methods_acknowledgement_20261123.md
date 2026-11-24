# M2-06 — accepted canonical History and ItemKNN replays

**Date:** 23 November 2026 (Asia/Bangkok)

**Owner:** M2

**Decision:** `accepted` for the ML correctness, supplied-receipt and persisted-output
review of the two exact run/attempt identities below. This is the published M2
owner decision, not a draft. Team-level acceptance and final report review remain
separate.

## Accepted run identities

| Method | M3 run / attempt | Execution source | Actual manifest SHA-256 |
|---|---|---|---|
| History + Popularity | `m3-history-popularity-v5-rerun-20261121-07` / `01` | `959b812c8c51551c9d0dd4928d03e70bb8e7449c` | `f3880ecad41ff700e91a98a732d5d3c3c39bd60e0ab2e9fec07cd70c4dad510a` |
| LSO ItemKNN + Popularity | `m3-itemknn-v5-replay-20261121-04` / `01` | `c7a0158b07e7181cf2f1ce2e2f01fc71e2886c4c` | `f4f6c7bdf0f972798c1d79be3c0181731bab459dc7a45c1a417929df6c806eb9` |

Both use H03 preparation manifest SHA-256
`a49cf4560fa80e207584fbca9ba88f3e6e395253395e3a1b6df48d1a97c76fdd`, with
21,331 positive train interactions, 2,697 train users, 11,188 candidates,
78 frozen evaluation users, 100 eligible labels and K=10. Each method produces
780 recommendation entries with zero missing evaluation users. The generation
scope is `evaluation_users`; seen-item policy and missing-prediction denominators
remain the frozen protocol's policies.

## Verified results

| Method | Reported MAP@10 | Reported macro Recall@10 | Reported coverage@10 |
|---|---:|---:|---:|
| History + Popularity | 0.1863425925925926 | 0.34134615384615385 | 0.03316052913836253 |
| LSO ItemKNN + Popularity | 0.03463319088319089 | 0.1111111111111111 | 0.033518055058991775 |

M2 independently recomputed per-user AP/recall and all three aggregate metrics
from the persisted ranked lists and H03 labels/catalog. Absolute tolerance is
`1e-6`, with no relative-tolerance substitution. The ItemKNN recomputation differs
from the stored MAP only by floating-point summation at approximately 7e-18.
Counts, identities and ranked item arrays are checked exactly.

## Checks completed by M2

- Declared source/config/implementation hashes match the frozen Git sources;
  preparation input identity matches H03.
- History's ten and ItemKNN's twenty-six declared Parquet files match SHA-256 and
  byte counts, with complete inventories. Metrics/read-back/comparator manifest
  references match the actual received bytes and producer references.
- All three History and all seven ItemKNN tables match their M2 producer schemas,
  counts and exact row multisets. Nested top-10 arrays retain their stored order.
- The full History producer, persisted-readback and comparator commands have
  complete, identity-matched arguments and recorded exit code zero. ItemKNN's
  supplied producer/read-back/comparator commands and receipts agree with its run.
- Raw product-ID tie handling, duplicate-free lists/fallback, K_effective=10,
  frozen population and every user's metric denominators are valid.
- An independent Python implementation rebuilt weighted History/fallback from
  train interactions and reproduced all predictions.
- Independent ItemKNN reconstruction reproduced support/co-occurrence, LSO,
  HALF_UP quantization, late per-user/source top-50, integer-score aggregation,
  fallback, diagnostics and predictions. It recovered 708,970 pair contributions,
  682,474 graph edges, 208,661 expansion rows and 32,312 retained neighbors;
  recommendations comprise 740 KNN and 40 popularity-fallback entries.
- Both M3 comparators report `differences=[]`, absolute tolerance `1e-6`, and
  `same_run_control=false`. History checks all three tables and ranked lists;
  ItemKNN checks all seven tables.

The final publication check reran the direct Parquet/reference audit with
PyArrow 21.0.0 / host Python 3.13.7. This is verification, not a new producer run
or performance measurement. No new model, tuning or final-test access occurred.

## Resolved handoff issues and evidence boundary

The supplied canonical History 07 manifest, read-back, comparator and full
commands resolve the previous missing canonical-receipt/abbreviated-command gap.
The older `m3-history-popularity-v5-replay-20261121-01` remains historical and is
not relabelled as canonical run 07.

The corrected History ZIP hash is
`56c0397ac0fbe3659ebb7ab03112151d6d9cef1e020f2e873980a60b34b1ccb2`.
The [M3 technical acknowledgement](m3_added_methods_acknowledgement_20261121.md)
records resolution of the earlier 38-file delivery gap. Its historical filtered
484-input receipt is preserved alongside the later closure record.

History's `independent_actor_verified_by_comparator=false` is the comparator's
scope limit: persisted equality does not authenticate the actor. M3's execution
attribution is separately supported by its supplied commands and technical
acknowledgement. `model_refitted=false` describes read-back; the distinct producer
command is recorded separately. These fields are preserved.

Configs, old manifests, M3 receipt/evidence snapshots and original output bytes
are unchanged. In particular, this ACK does not rewrite historical
`official_comparison`, `consumer_acceptance`, method-status or protocol-status
fields. The current M2 owner decision is recorded here and in the
[machine-readable ACK](m2_added_methods_acknowledgement_20261123.json).

## H05 / report next actions

M2-06 ML review for the two named runs is complete. M1/M3 should record the
remaining owner/team closure in the current acceptance ledger and H05. This ACK
does not certify the final report/slides, close F06, or claim cloud/full-data/
production/final-test validation.

M3 can integrate the already-published [E2 handoff](../e2_m2_to_m3_handoff_20261122.md)
and request final M2 review of the combined methods/results/limitations narrative.
M3 receipt of this new ACK has not been separately confirmed; publication is via
the shared `m2/m02-evaluation-contract` branch.

## Message for M1/M3

M2 chốt **accepted** cho History canonical `m3-history-popularity-v5-rerun-20261121-07`
và ItemKNN `m3-itemknn-v5-replay-20261121-04`, cùng attempt `01`. Source/config/input,
counts, thứ tự top-10, per-user metrics và comparators đã kiểm; 3/3 và 7/7 bảng
khớp producer. Hai phương pháp giữ cùng 78 users, 100 labels, 11.188 candidates,
K=10, missing users=0; tolerance `1e-6`, differences rỗng. Receipts History còn
thiếu trước đây đã đủ. ACK và evidence đã công bố trên nhánh M2; nhờ M1/M3 ghi
nhận phần owner/team closure và H05 còn lại, đồng thời ghép E2 vào report/slides.
