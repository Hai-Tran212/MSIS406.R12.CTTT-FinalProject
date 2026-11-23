# E-Commerce Recommendation: Four-Method Development Evaluation and Local Preparation Experiment

**Status:** English technical draft. M2 reviewed and corrected the ML
Methods/Results/Limitations against persisted evidence on 24 November 2026.
M2-06 accepted the canonical additional-method replays on 23 November. M1's
data/environment narrative review, team acceptance, final layout and submission
freeze remain separate. The filename retains the draft's original creation date.

## 1. Executive summary

We compare weighted popularity, weighted user history plus popularity, implicit
ALS and a leave-scoring-user-out (LSO) binary ItemKNN variant on the same frozen
development population: 78 users, 100 eligible purchase labels, 11,188 candidate
items and K=10. Weighted history has the highest observed MAP@10 and macro
Recall@10. ItemKNN covers the most distinct items but has the lowest ranking
metrics. The implemented methods provide different signals and are not isolated
ablations of model family.

A separate fixed-workload systems experiment, E2, changes local task concurrency
from one to two. Median complete preparation-stage time decreases from 64.85 s
to 44.85 s (1.446× observed speedup); full Docker command time decreases from
69.64 s to 49.75 s (1.400×). These are descriptive single-laptop measurements.
Neither experiment establishes production quality, population-wide superiority,
causal business value, full-data performance or multi-node scalability.

## 2. Data selection and temporal scope

H02 v5 retains users by a fixed user-hash policy from the immutable v4 cohort:
60 declared residues modulo 101. All retained-user events within the declared
study window are kept, preserving within-window history across train and holdout.
The subset is bounded by resources; hash selection and event coverage do not
establish full-source representativeness.

| Quantity | Observed value |
|---|---:|
| Selected raw events / duplicates removed / quarantined events | 60,983 / 58 / 0 |
| Silver events | 60,925 |
| Train / development-holdout events | 38,140 / 22,785 |
| Positive train users / train-catalog candidates | 2,697 / 11,188 |
| Distinct positive train user-item pairs | 21,331 |
| Raw purchase-label users / excluded label users | 159 / 81 |
| Frozen evaluation users / eligible purchase-label pairs | 78 / 100 |

All timestamps are UTC. Training uses **[2019-10-01, 2019-11-01)** and
development holdout uses **[2019-11-01, 2019-11-15)**: starts are inclusive and
ends exclusive. Holdout purchases supply labels; they do not enter train
preferences, ID mappings or catalog construction. ML stages select no Silver
partition dated 15 November onward. Upstream source sampling is separate and
may parse out-of-window timestamps when filtering, so this is not a claim that
the whole project never read any such raw-source bytes.

Of 212 distinct raw holdout purchase pairs, 83 involve cold users and 41 cold
items, with 12 in both sets. Thus `212 − (83 + 41 − 12) = 100` pairs are eligible.
The excluded 112/212 pairs (52.83%) are a pair-level exclusion count, not 52.83%
of all transaction events. Labels are deduplicated user-item purchase pairs.

## 3. Methods and evaluation protocol

### 3.1. Shared preparation and population

For each train user-item pair, preference strength is the sum of event weights:
view=1, cart=3, purchase=5 and remove_from_cart=0. Only positive strengths create
interactions and deterministic integer ID mappings sorted by raw IDs. The
candidate catalog contains all positive-train items. Eligible labels are distinct
holdout purchases by known train users of train-catalog items; evaluation users
have at least one eligible label and are frozen before predictions are joined.

Every method uses the identical preparation manifest, item mapping, catalog,
users, labels and K=10. Previously seen items remain eligible. All methods
generate for the 78 evaluation users, not a capped serving subset or every train
user. Missing or empty predictions would remain in the denominator with zero
contribution; all observed lists contain ten distinct candidates.

### 3.2. Four fixed methods

- **Weighted popularity:** rank items by total train preference, with raw
  product ID ascending for ties. The same ordering is used for each user.
- **Weighted history + popularity:** rank a user's train items by preference,
  then raw product ID; fill remaining slots from global weighted popularity
  without duplicates. It uses neither recency nor view/cart transition sequences.
  For effective K=m, history rank r gets ordinal score `2m−r+1`; fallback retains
  `m−r+1` from its global popularity rank.
- **Implicit ALS:** rank 8, ten iterations, regParam 0.1, alpha 40, seed 42 and
  two user/item blocks. For positive strength r_ui, implicit preference is one
  and confidence is `1+40*r_ui`; unobserved pairs have preference zero and
  baseline confidence one. Latent-vector dot products rank the full candidate
  catalog using blockwise exact scoring. This follows the implicit-feedback
  distinction in [Spark 3.5.3](https://github.com/apache/spark/blob/v3.5.3/docs/ml-collaborative-filtering.md).
- **LSO binary ItemKNN + popularity:** count each positive user-item pair once.
  For source i in user u's history, remove u from source support; remove u from
  target support and co-occurrence when target j is also in that history. Drop
  diagonal and zero-peer edges. Similarity is
  `c_ij^(-u) / (sqrt(n_i^(-u)*n_j^(-u)) + 10)`. This is denominator-regularized
  cosine, not support-multiplier shrinkage. The denominator form is present in
  [Dacrema's author implementation](https://github.com/MaurizioFD/RecSys2019_DeepLearning_Evaluation/blob/master/Base/Similarity/Compute_Similarity_Python.py);
  our disclosed variant omits its epsilon and adds user-specific leave-out.
  Multiply similarity by 1e9, HALF_UP round to an integer, select top 50 per
  (scoring user, source item) **after leave-out**, and sum these integers over
  binary history. Break ties by raw product ID. Positive KNN candidates precede
  distinct popularity fallback using the same ordinal priority tiers as History.

Item-based neighborhood work such as [Sarwar et al. (2001)](https://grouplens.org/site-content/uploads/Item-Based-WWW-2001.pdf)
motivates the fourth method; the LSO/binary/regularized/quantized configuration
here is an engineering variant, not an exact reproduction of that paper. Lambda
10 and top-50 are fixed assumptions, not tuned optima. Weighted and binary
signals differ between methods. Ranking scores, similarities and ordinal
priorities are method-specific and are not calibrated purchase probabilities.

This report reuses frozen producer outputs; no new fit occurs during review.
ItemKNN specification commit `2bdf24c` preceded its quality run. Earlier baseline
results and development-holdout EDA/sizing were already known; this remains an
exploratory development comparison, not a blind confirmatory test.

### 3.3. Metrics

For each frozen user u, AP@10 is the sum of precision at matching ranks divided
by `min(10, number of eligible labels for u)`. Recall@10 is hits divided by that
user's complete eligible label count. MAP@10 and macro Recall@10 average over
all 78 users. Catalog coverage is distinct recommended items divided by 11,188.
Effective K is `min(10, catalog size)`, which is ten here. Pooled label hits,
hit users and seen/unseen recovery have different denominators; they are not
alternative definitions of macro Recall.

## 4. Quality results and analysis

| Method | MAP@10 | Macro Recall@10 | Coverage@10 | Missing users | Hit users | Label hits |
|---|---:|---:|---:|---:|---:|---:|
| Weighted popularity | 0.100631 | 0.247863 | 0.0894% | 0 | 21/78 | 21/100 |
| History + popularity | 0.186343 | 0.341346 | 3.3161% | 0 | 31/78 | 32/100 |
| LSO binary ItemKNN + popularity | 0.034633 | 0.111111 | 3.3518% | 0 | 10/78 | 11/100 |
| Implicit ALS | 0.112444 | 0.244658 | 1.5195% | 0 | 21/78 | 22/100 |

History leads the observed ranking metrics. ItemKNN covers 375 distinct items
versus History's 371 but recovers 11 labels versus 32. Coverage measures catalog
reach; it does not establish semantic diversity, relevance, discovery or value.
ALS reaches 170 items versus popularity's ten, while its point MAP is higher and
macro Recall slightly lower. Different user-level denominators explain why more
total hits need not imply higher macro Recall.

### 4.1. Seen/unseen recovery and source attribution

Seen means a positive train interaction for the same user-item pair. Unseen
labels are new to that user but still in the train catalog; they are not cold
items. Counts below are pooled label recovery, not user-macro metrics.

| Method | Seen label hits | Unseen label hits | Distinct recommended items |
|---|---:|---:|---:|
| Weighted popularity | 9/30 | 12/70 | 10 |
| History + popularity | 24/30 | 8/70 | 371 |
| LSO binary ItemKNN + popularity | 5/30 | 6/70 | 375 |
| Implicit ALS | 14/30 | 8/70 | 170 |

History's eight unseen-label hits come from popularity fallback. Its 24/30 seen
hits support a within-cohort history-recovery explanation, not identification
of short-term intent, repeat-purchase causality or a recency effect. ItemKNN has
740/780 KNN-origin entries and 40 fallback entries; all 11 hits are KNN-origin.
Its low metrics cannot be explained by fallback dominating this run. Six unseen
hits do not establish a discovery advantage over the other three methods.

### 4.2. Paired descriptive uncertainty and list overlap

We use 10,000 paired user bootstrap samples, seed 42, sharing sampled user indices
across all methods and both metrics. Percentile 95% intervals are conditional on
the selected cohort and fixed fitted models. Six pairs times two metrics are
exploratory, without multiplicity correction; no confirmatory statistical
significance or population-wide superiority is claimed. Mean top-10 Jaccard is
set overlap, not ranking quality or catalog concentration.

| A minus B | Mean Jaccard | Delta MAP [95% CI] | Delta Recall [95% CI] |
|---|---:|---:|---:|
| als minus popularity | 0.180149 | 0.011813 [-0.036706, 0.059997] | -0.003205 [-0.100427, 0.094017] |
| als minus history_popularity | 0.147021 | -0.073899 [-0.126232, -0.025160] | -0.096688 [-0.188034, -0.003205] |
| als minus item_knn | 0.147066 | 0.077811 [0.015008, 0.145851] | 0.133547 [0.034188, 0.236111] |
| popularity minus history_popularity | 0.378675 | -0.085712 [-0.153231, -0.024079] | -0.093483 [-0.179487, -0.008013] |
| popularity minus item_knn | 0.142053 | 0.065998 [0.008037, 0.128461] | 0.136752 [0.025641, 0.252137] |
| history_popularity minus item_knn | 0.094461 | 0.151709 [0.081300, 0.228778] | 0.230235 [0.126603, 0.339209] |

For ALS minus popularity, both intervals span zero. The evidence supports neither
an accuracy-superiority claim nor proof of equivalence. History's favorable
conditional intervals describe this fixed development comparison and do not
remove selection, cohort or training uncertainty.

### 4.3. Illustrative ranked outputs

User indices 78 and 66 are the first sorted ItemKNN hit and no-hit examples in
the saved outcome-stratified examples. They are illustrations, not a
representative sample. Products below are raw IDs; matches refer to top-10.

| User index | Method | First three product IDs | Matched purchase-label products |
|---|---|---|---|
| 78 | popularity | 1004856, 1004767, 1005115 | 1004767 |
| 78 | history_popularity | 1004858, 1303355, 1306686 | 1004767 |
| 78 | item_knn | 1004209, 1004833, 1005100 | 1004767 |
| 78 | als | 1004767, 1004836, 1005100 | 1004767 |
| 66 | popularity | 1004856, 1004767, 1005115 | 1004870 |
| 66 | history_popularity | 14701435, 14700028, 14700405 | 1004870 |
| 66 | item_knn | 14700096, 14701260, 14701163 | none |
| 66 | als | 1004767, 14701435, 13200019 | none |

An unmatched item is not a verified dislike; offline purchase labels are a proxy
for this task, and the experiment contains no exposure or online causal evidence.

## 5. Processing and performance evidence

### 5.1. Bounded distributed preparation/scoring

The train matrix has 30,174,036 possible user-item cells and 21,331 positive
pairs: density about 0.070693%, or 99.929307% unobserved. There are 8,048
single-user items (71.9% of the catalog). ItemKNN's train self-join contributes
708,970 off-diagonal rows, producing 682,474 distinct directed edges. Evaluation
history expansion is 208,661 rows; 32,312 neighbors remain after LSO/top-50.
Declared intermediate guards stay at one million rows. The conservative
78×11,188=872,664 candidate-pair budget is not an ItemKNN Cartesian-product claim.

Recorded model-stage wall times include different combinations of fitting,
ranking, evaluation, writes and reconstruction; they cannot rank algorithm
efficiency. Frozen observations and their scopes remain in the
[M2 manuscript](four_method_comparison_20261120.md). E2 compares one fixed
preparation stage rather than different model pipelines.

### 5.2. E2: one versus two local task threads

E2 uses preparation source `9ed413c` and measurement helpers `ca0d2a0` on the
same 60,925-event input: 180 selected Parquet files, 6,945,293 bytes. Both settings
fix default parallelism 4, SQL shuffle partitions 4, AQE disabled, UTC and a
verified 1 GiB JVM maximum heap. The immutable runtime contains Python 3.11.14,
Java 11.0.29 and Spark 3.5.3. The laptop has an i5-1335U; Docker exposes 12 CPUs
and 8,162,918,400 bytes RAM, with no container CPU quota. These are capacity/
configuration values, not peak-memory measurements. This deliberate E2 profile
differs from original H03 defaults and does not force four partitions per stage.

Two full preflights were excluded. Eight serial fresh-container/JVM runs followed
`A B B A B A A B`, with A=`local[1]`, B=`local[2]` and 45 seconds before every
measured command. All five tables from all ten executions matched H03.

| Setting | n | Complete stage call C, median (min–max), s | Full command W, median (min–max), s | Median per-run outside-stage share |
|---|---:|---:|---:|---:|
| `local[1]` | 4 | 64.85 (63.79–66.30) | 69.64 (68.75–70.98) | 6.88% |
| `local[2]` | 4 | 44.85 (44.54–44.95) | 49.75 (49.47–50.00) | 9.97% |

Observed ratio-of-median speedups are 1.446× for C (30.85% lower time) and
1.400× for W (28.56% lower). C times the whole unchanged preparation call after
Spark is ready; W times the full Docker command. The receipt timer R ends before
late validation/publication and must not substitute for C. `(W−C)/W` is the
outside-call interval share, not fixed startup overhead or Amdahl's serial
fraction. Its group medians of 6.88% and 9.97% do not support an outside-stage-
overhead-dominates explanation; internal costs were not separately profiled.

![E2 individual elapsed times; numbers denote run order and lines medians](figures/e2_preparation_threads_20261122.png)

Four observations per setting are descriptive. Min–max ranges are not confidence
intervals or significance tests. The paired user bootstrap in Section 4 concerns
quality metrics and is not applied to these runtime observations. See the
[full E2 result and evidence](e2_preparation_results_20261122.md).

## 6. Limitations

- **Selection and cold scope.** The 78-user/100-label warm cohort is small and
  conditional on user-hash selection, train-catalog membership and purchase
  eligibility. Complete within-window history does not imply full-source or
  deployment representativeness. Cold-user/item results are not measured here.
- **Development exposure and uncertainty.** Holdout aggregates were inspected
  during EDA/resource sizing; baseline results preceded the extensions. This is
  not an untouched final test. Bootstrap intervals do not include retraining,
  sampling-policy, cohort-selection or repeated-development uncertainty.
- **Confounded method choices.** One binary peer-only ItemKNN configuration was
  evaluated. Sparsity, binary versus weighted signals, LSO, lambda, neighbor count
  and fallback jointly differ. Their individual causal effects cannot be inferred.
  A singleton source has no peer evidence when scoring its only owner; this does
  not globally remove every singleton item from all users' candidates.
- **Proxy outcomes.** Seen-item allowance makes this a mixture of seen/unseen
  purchase recovery. History contains no recency feature. Catalog reach and list
  overlap do not establish novelty, semantic diversity, user value or sales lift.
  Unobserved purchases are not verified negative preferences.
- **Local systems evidence.** E2 retained AC-connected Balanced mode; background
  applications were not closed. CPU-load snapshots before preflight and after
  verification were 59% and 18%, not per-run load traces. Temperature/frequency
  were unmeasured; OS cache was permitted, and warmup did not warm later JVMs'
  JIT. Fixed cooldown/order do not ensure equal thermal or scheduling conditions.
  Peak RAM is unavailable. A small fragmented workload on one laptop cannot
  establish full-data, cloud, worker-node or multi-node scalability.

## 7. Reproducibility, owner review and evidence

The recommendation producers used the pinned local runtime; exact configs and
input identities remain in immutable receipts. Baseline H04 replay used source
`9ed413c5f6fa2120b9a5f8fa0b9d6d2b790a746e` and passed supplied
preparation/read-back/comparator checks at absolute metric tolerance `1e-6`.

| Method | Source | M3 run / attempt | Verification |
|---|---|---|---|
| History + popularity | `959b812c8c51551c9d0dd4928d03e70bb8e7449c` | `m3-history-popularity-v5-rerun-20261121-07` / `01` | Producer/read-back/comparison PASS; all 3 tables equal |
| LSO ItemKNN | `c7a0158b07e7181cf2f1ce2e2f01fc71e2886c4c` | `m3-itemknn-v5-replay-20261121-04` / `01` | Producer/read-back/comparison PASS; all 7 tables equal |

Table contents/ranked arrays match exactly; aggregate metrics use `1e-6` tolerance.
M2-06 accepted both additional-method runs on 23 November. The earlier 38-file
History-overlay gap is resolved in M3's corrected-delivery record. Old recovery
runs and historical flags are preserved, not relabelled as new producer evidence.
Current ML acceptance is recorded in the owner ACK; it does not automatically
set team-wide flags, certify cloud/final-test validation or close submission.
This 24 November M2 review covers the ML narrative in this draft; M1 and the team
retain data/environment/final-report responsibilities.

Evidence for integration:

- [Four-method manuscript](four_method_comparison_20261120.md) and
  [dated producer analysis](evidence/item_knn_v5_20261120.json).
- [E2 results](e2_preparation_results_20261122.md),
  [frozen protocol](e2_preparation_protocol_20261121.md),
  [per-run evidence](evidence/e2_preparation_threads_20261122.json) and
  [vector figure](figures/e2_preparation_threads_20261122.svg).
- [M2-06 ACK](evidence/m2_added_methods_acknowledgement_20261123.md) and
  [receipt identities](evidence/m2_added_methods_acknowledgement_20261123.json).
- [24 November narrative review](report_review_20261124.md) and
  [independent numerical verification](evidence/report_review_20261124.json).
- [M3 replay record](m3_additional_methods_replay_20261121.md),
  [historical replay summary](evidence/m3_additional_methods_replay_20261121.json)
  and [data/environment profile](evidence/m3_data_environment_review_20261121.json).

## 8. Assistance disclosure

AI assistance supported implementation, fixture design, evidence checking and
draft revision. Automated verification covers specific recorded properties;
it does not replace the authors' responsibility for final interpretation,
owner approvals, English presentation or submission.
