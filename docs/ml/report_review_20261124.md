# M2 Methods / Results / Limitations review — 24 November 2026

**Result:** the existing four-method quality numbers were correct. The current
M2 manuscript and M3 report draft are now synchronized with all four methods,
E2 and the published M2-06 acceptance. ML narrative review is complete for these
revised files; M1 data/environment review, slides, final layout and team approval
remain separate.

## Reviewed documents and scope

- [Current M2 four-method manuscript, now including E2](four_method_comparison_20261120.md).
- [Revised M3 technical report](m3_report_draft_20261119.md).
- [Original E2 results and limitations](e2_preparation_results_20261122.md): checked,
  retained unchanged along with its protocol, raw evidence and PNG/SVG.
- Historical [two-method](baseline_methods_results_limitations_20261119.md) and
  [three-method](three_method_comparison_20261120.md) sections: their metric/scope
  history was inspected and retained unchanged. Their old status notes describe
  their dates, not current acceptance; use the consolidated manuscript and ACK.

This review used persisted outputs and existing observations. It did not train,
tune, change the cohort, access final-test partitions or create new E2 timings.
The [machine-readable record](evidence/report_review_20261124.json) contains the
independent numerical checks and normalized manuscript fingerprints.

## Corrections and additions

| ID | Finding | Completed correction |
|---|---|---|
| R01 | Manuscripts still described M2/additional-method review as pending | Linked the 23 November canonical M2-06 ACK; separated current technical/narrative review from team/final acceptance |
| R02 | M3 date window wording could imply inclusion of 15 November | Stated exact UTC half-open train/holdout windows and distinguished ML partition access from upstream raw timestamp filtering |
| R03 | M3 Methods omitted weights, metric denominators and important ItemKNN details | Added positive-pair preparation, warm frozen population, repeat/missing policy, confidence semantics, binary LSO, denominator regularization, HALF_UP quantization, late per-user/source top-50 and ordinal fallback |
| R04 | M3 lacked E2 | Integrated the measured C/W table, figure, fixed profile, ordering, warmups and timer definitions into both current manuscripts |
| R05 | M3 omitted most supplied diagnostic/uncertainty evidence | Added seen/unseen recovery, source attribution, all six paired bootstrap/Jaccard rows and verified examples with selection disclosure |
| R06 | Interpretation needed tighter boundaries | Distinguished pooled hits from macro recall, catalog reach from diversity/discovery, repeat recovery from recency/causality, and uncertainty from superiority or equivalence |
| R07 | Runtime interpretation needed a measured scope | Kept model-stage observations separate from E2; outside-call time is not fixed overhead/serial fraction, min–max is not a CI, and user bootstrap is not a runtime analysis |
| R08 | M3 said semantic tables matched within metric tolerance | Clarified exact table/ranked-array equality versus `1e-6` aggregate-metric tolerance |
| R09 | Old validation counts could look like a new regression run | Labelled 398 tests / nine delivery controls as the dated ItemKNN implementation record, not a new full-suite run |
| R10 | The document index emphasized older two-/three-method sections | Made the consolidated four-method/E2 manuscript and M3 draft the current entry points while preserving historical files |

## Independent numerical verification

Physical Parquet was reread with PyArrow 21.0.0, preserving stored recommendation
array order. The audit rechecked producer/preparation references and payload
hashes, population equality, K, duplicate-free lists, raw-ID tie order and every
user's AP/recall. Model quality and diagnostics agree with frozen evidence within
`1e-12`, tighter than the replay tolerance of `1e-6`.

| Method | MAP@10 | Macro Recall@10 | Coverage | Seen / unseen hits | Hit users |
|---|---:|---:|---:|---:|---:|
| Weighted popularity | 0.100631 | 0.247863 | 0.0894% | 9/30; 12/70 | 21/78 |
| Weighted history + popularity | 0.186343 | 0.341346 | 3.3161% | 24/30; 8/70 | 31/78 |
| LSO binary ItemKNN + popularity | 0.034633 | 0.111111 | 3.3518% | 5/30; 6/70 | 10/78 |
| Implicit ALS | 0.112444 | 0.244658 | 1.5195% | 14/30; 8/70 | 21/78 |

All six pairs, mean Jaccards, metric deltas and percentile bounds were recomputed
using the declared common 10,000 paired user samples, seed 42. The audit also
checked the saved outcome-stratified examples, including every product ID in the
eight illustrative rows. No new quality result or selected configuration was
introduced.

History uses 460 history-origin and 320 popularity-fallback entries; its 24/8
hits follow those sources, and all eight unseen-label hits are fallback-origin.
ItemKNN uses 740 neighborhood and 40 fallback entries, with 11/0 label hits.
The train matrix density is 0.0706932278%; the singleton count is 8,048. Cold
exclusion is 112/212 distinct purchase pairs, not transaction events.

E2's eight observations were separately recomputed: medians, min/max values,
per-run outside-stage shares and both ratio-of-median speedups agree exactly
with the published summary. Two preflights are excluded; all 50 output tables
remain verified against H03. No runtime significance or scaling claim was added.

## Scientific interpretation retained

- History is the highest observed ranking method on this selected development
  cohort. It does not identify a recency effect or causal purchase intent.
- ALS-minus-popularity intervals span zero; this is neither proof of superiority
  nor an equivalence test. All paired intervals are exploratory and conditional.
- The fixed LSO/binary/regularized ItemKNN has low ranking metrics despite broad
  catalog reach. No ablation isolates sparsity, LSO, weighting or lambda as the
  cause. A singleton is not globally removed for every scoring user.
- E2 observed 1.446× stage-call and 1.400× command-wall speedups on one laptop.
  C and W keep their defined scopes; 6.88%/9.97% outside-call shares do not
  establish fixed overhead or an Amdahl serial fraction.
- Holdout exposure, warm exclusions, proxy labels, lack of multiplicity
  correction, local/background/cache conditions and unavailable peak RAM remain
  disclosed. Untouched final-test and production validation are not claimed.

## Primary-source checks

The report's method descriptions were checked against local implementations and
the following primary sources on 24 November 2026:

- [Spark 3.5.3 collaborative-filtering documentation](https://github.com/apache/spark/blob/v3.5.3/docs/ml-collaborative-filtering.md):
  implicit preference/confidence interpretation and ALS settings.
- [Spark 3.5.3 functions source](https://github.com/apache/spark/blob/v3.5.3/python/pyspark/sql/functions.py):
  `round` uses HALF_UP; the project's quantized method is disclosed explicitly.
- [Dacrema author implementation](https://github.com/MaurizioFD/RecSys2019_DeepLearning_Evaluation/blob/master/Base/Similarity/Compute_Similarity_Python.py):
  additive denominator regularization; it is not presented as the same LSO method.
- [Sarwar et al. (2001)](https://grouplens.org/site-content/uploads/Item-Based-WWW-2001.pdf):
  item-based recommendation motivation, not validation of this custom variant.

## Handoff and remaining review

M3 can use the revised report/M2 manuscript and existing E2 figure directly from
the M2 branch. Synchronize the slide narrative and figure captions with these
scopes before final freeze. M1 still reviews data/environment wording; team
acceptance and final layout/submission remain separate. Later changes to numbers,
methods or claims require review of the affected narrative again. Historical
producer and acceptance snapshots are not rewritten by this document review.
