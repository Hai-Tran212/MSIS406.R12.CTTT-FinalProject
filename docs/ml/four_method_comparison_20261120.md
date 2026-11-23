# Four-Method Recommendation Experiment: Methods, Results and Limitations

M2 contribution, originally 20 November 2026; narrative reviewed and updated
24 November 2026. Four-method numbers, all six paired comparisons, examples and
E2 timings were recalculated from saved outputs. M3's canonical added-method
replays passed and [M2-06 accepted their ML review](evidence/m2_added_methods_acknowledgement_20261123.md).
Final team/report acceptance remains separate. The historical two-/three-method
manuscripts and H03 receipts are retained unchanged. The dated
[producer evidence](evidence/item_knn_v5_20261120.json) remains immutable; the
[current narrative review](report_review_20261124.md) records this revision.

## Methods

We compare four fixed recommendation methods for future purchases by known
users. The H02 v5 history-preserving cohort contains 60,925 Silver events after
58 duplicate removals, with no quarantined events. Training uses 38,140 events
in [1 October, 1 November 2019); development holdout uses 22,785 events in
[1 November, 15 November 2019), all UTC. Holdout purchases define labels;
ML preparation selects no Silver partition dated 15 November onward. The v5
policy retains 60 declared user-hash residues modulo 101 from the immutable v4
cohort, keeping every retained user's event within the study window. This
preserves within-window history, not an entire user lifetime. Source sampling
is separate from ML access and may parse timestamps outside the selected window.

Positive training user-item preferences sum event weights: view=1, cart=3,
purchase=5 and remove-from-cart=0. The prepared input has 21,331 distinct
positive pairs, 2,697 users and 11,188 items. All methods use the same item
mapping, candidate catalog, evaluation protocol and frozen 78-user population,
with 100 eligible purchase-label pairs. Of 212 raw holdout purchase pairs,
83 involve cold users and 41 cold items (12 in both), leaving 100 eligible
pairs. Thus 112/212 distinct purchase pairs (52.83%) are outside warm evaluation;
this is not a fraction of all transaction events. This warm-user/train-catalog
eligibility is part of the study scope.

Weighted popularity ranks items by summed training preference for everyone.
Weighted history ranks each user's training preferences, then fills distinct
remaining slots with weighted popularity. It uses no recency signal or event
transition sequence. Implicit ALS uses rank 8, ten iterations, regularization
0.1, alpha 40, seed 42 and two user/item blocks. Its latent-factor dot products
are ranking scores, not purchase probabilities. For positive strength r_ui,
implicit ALS uses observed preference p_ui=1 and confidence c_ui=1+40*r_ui;
unobserved pairs have preference zero and baseline confidence one. Blockwise
exact scoring ranks the full train catalog for the frozen evaluation users;
it does not export recommendations for every training user. This report reuses
the original validated producer outputs; no model is refitted for narrative review.

The fourth method is a disclosed **leave-scoring-user-out (LSO) binary ItemKNN**
variant. Item-neighborhood recommendation is motivated by
[Sarwar et al. (2001)](https://grouplens.org/site-content/uploads/Item-Based-WWW-2001.pdf).
Build binary item support n_i and pair cooccurrence c_ij from all training users.
For source item i in user u's history, subtract u's contribution from the source
degree; subtract it from the target degree and cooccurrence only if target j is
also in that history. Exclude diagonal and zero-peer edges. The similarity is
`c_ij^(-u) / (sqrt(n_i^(-u) * n_j^(-u)) + 10)`.

This denominator regularization follows a form used in
[Dacrema's author implementation](https://github.com/MaurizioFD/RecSys2019_DeepLearning_Evaluation/blob/master/Base/Similarity/Compute_Similarity_Python.py),
without its epsilon because the denominator here is at least 10. It uses an
additive denominator regularizer rather than a separate support multiplier.
Lambda 10 is an engineering assumption,
not an empirically optimal choice. LSO isolates peer evidence; including a
user's valid training observations in a global graph would not itself be
temporal leakage. This design is not an isolated ablation of LSO versus global
ItemKNN, since no second ItemKNN variant was run.

Each edge similarity is multiplied by 1e9, HALF_UP rounded and stored as an
integer. Top 50 neighbors are selected per (scoring user, source item) **after**
leave-out, ordered by integer similarity then raw target product ID. Scores
sum these integers over the user's binary history. Candidate ties again use
raw product ID. Integer accumulation removes floating reduction-order ties;
this quantized score is the declared algorithm, not an unreported approximation.
Spark's rounding implementation is documented in its
[3.5.3 source](https://github.com/apache/spark/blob/v3.5.3/python/pyspark/sql/functions.py).

Keep up to m=min(10,catalog size) positive KNN candidates, then fill from
weighted popularity without duplicates. All methods allow previously seen
items. The selected KNN rank r receives ordinal score 2m-r+1; fallback keeps
m-r+1 from its global popularity rank. Integer similarity sums and source
attribution are saved separately. Neither these ordinal scores nor similarities
are calibrated probabilities. The single configuration and analysis plan were
committed at `2bdf24c` before ItemKNN quality was observed, under SCOPE-003.
Earlier development holdout exploration prevents describing this as a blind test.

For each frozen user, AP@10 divides the sum of precision at relevant ranks by
min(10,number of eligible labels). Recall@10 divides hits by that user's labels;
we report the macro user average. Coverage divides distinct recommended items
by the full 11,188-item catalog. Missing predictions would stay in the population
with zero contributions; all four methods produced complete ten-item lists.

## Results

| Method | MAP@10 | Macro Recall@10 | Catalog coverage | Hit users | Label hits |
|---|---:|---:|---:|---:|---:|
| Weighted popularity | 0.100631 | 0.247863 | 0.0894% | 21/78 | 21/100 |
| Weighted history + popularity | 0.186343 | 0.341346 | 3.3161% | 31/78 | 32/100 |
| LSO binary ItemKNN + popularity | 0.034633 | 0.111111 | 3.3518% | 10/78 | 11/100 |
| Implicit ALS | 0.112444 | 0.244658 | 1.5195% | 21/78 | 22/100 |

These are observed fixed-configuration development results. Raw label-hit counts
and macro Recall have different denominators; their order can differ. We do
not choose parameters or replace the cohort in response to these outcomes.

Weighted history has the highest observed MAP and macro Recall in this cohort.
ItemKNN has the largest observed coverage (375 distinct items versus History's
371), but recovers only 11 labels versus History's 32. Four additional covered
items do not compensate for the loss of purchase-label recovery. The low
History/ItemKNN mean Jaccard (about 0.0945) shows distinct lists; list difference
does not establish recommendation quality. These findings describe the fixed
peer-only binary variant, not all neighborhood recommenders.

### Repeat and unseen-label recovery

Seen means that the same user-item pair has a positive training interaction.
Unseen-to-user labels are still train-catalog items, not cold items. The table
reports pooled recovery counts, not a second definition of macro Recall.

| Method | Seen label recovery | Unseen label recovery | Distinct recommended items |
|---|---:|---:|---:|
| Weighted popularity | 9/30 | 12/70 | 10 |
| Weighted history + popularity | 24/30 | 8/70 | 371 |
| LSO binary ItemKNN + popularity | 5/30 | 6/70 | 375 |
| Implicit ALS | 14/30 | 8/70 | 170 |

ItemKNN supplied 740 KNN-origin and
40 fallback-origin recommendation entries, recovering
11 and 0 labels respectively. This
separates the neighborhood contribution from fallback. Unseen-label recovery
describes held-out behavior; it is not evidence of causal recommendation discovery.
ItemKNN's 740/780 neighborhood-origin entries also show that its low observed
ranking metrics cannot be described as a result of fallback dominating this run.
Its six unseen-label hits do not exceed the eight from ALS or History, or the
twelve from popularity. These outcomes do not support claiming a discovery
advantage for this configuration.

History recovers 24/30 seen labels, while its eight unseen-label hits come from
popularity fallback. This supports a within-cohort history-recovery description,
not a causal explanation of purchase intent or proof that short-term/recency
modelling won: the heuristic contains no recency feature. ALS's higher point MAP
and broader catalog reach than popularity do not establish greater accuracy;
the paired intervals below span zero for both ALS-minus-popularity metrics.
That uncertainty also does not establish statistical equivalence.

### Pairwise overlap and conditional uncertainty

We use 10,000 paired user bootstrap samples, seed 42, sharing resampled user
indices across all methods and both metrics. The following percentile intervals
are conditional on the selected cohort and fixed fitted models. Six pairs and
two metrics are exploratory, without a multiplicity correction. No population
superiority or confirmatory statistical significance is claimed. Jaccard measures
set overlap, not ranking quality or catalog concentration. Deltas mean A minus B.

| A minus B | Mean Jaccard | Delta MAP [95% CI] | Delta Recall [95% CI] |
|---|---:|---:|---:|
| als minus popularity | 0.180149 | 0.011813 [-0.036706, 0.059997] | -0.003205 [-0.100427, 0.094017] |
| als minus history_popularity | 0.147021 | -0.073899 [-0.126232, -0.025160] | -0.096688 [-0.188034, -0.003205] |
| als minus item_knn | 0.147066 | 0.077811 [0.015008, 0.145851] | 0.133547 [0.034188, 0.236111] |
| popularity minus history_popularity | 0.378675 | -0.085712 [-0.153231, -0.024079] | -0.093483 [-0.179487, -0.008013] |
| popularity minus item_knn | 0.142053 | 0.065998 [0.008037, 0.128461] | 0.136752 [0.025641, 0.252137] |
| history_popularity minus item_knn | 0.094461 | 0.151709 [0.081300, 0.228778] | 0.230235 [0.126603, 0.339209] |

### Qualitative examples

Illustrations select the first sorted user index with an ItemKNN hit and the
first without a hit, within the saved first-three-per-stratum examples. This
outcome-stratified selection is illustrative, not representative. Full ranked
lists, labels, seen flags and all-user metrics are in the analysis artifact.

| User index | Method | First three raw product IDs | Correct products in top-10 |
|---|---|---|---|
| 78 | popularity | 1004856, 1004767, 1005115 | 1004767 |
| 78 | history_popularity | 1004858, 1303355, 1306686 | 1004767 |
| 78 | item_knn | 1004209, 1004833, 1005100 | 1004767 |
| 78 | als | 1004767, 1004836, 1005100 | 1004767 |
| 66 | popularity | 1004856, 1004767, 1005115 | 1004870 |
| 66 | history_popularity | 14701435, 14700028, 14700405 | 1004870 |
| 66 | item_knn | 14700096, 14701260, 14701163 | none |
| 66 | als | 1004767, 14701435, 13200019 | none |

## Execution and systems evidence

The implementation uses Spark 3.5.3 on the pinned local Docker image,
`local[2]`, driver 1g and four shuffle partitions. Before the training self-join,
708,970 off-diagonal pair-contribution rows pass the 1M guard. The persisted
graph has 682,474 directed unique edges. Before
user-history expansion, 208,661 rows pass the
1M guard; 32,312 per-user/source neighbors
remain after leave-out and top 50. The unchanged conservative scoring budget
is 872,664 user-catalog pairs; ItemKNN does not materialize that Cartesian product.

The producer command took 104.023s;
its receipt records 98.458s. Separate persisted
read-back took 70.258s; four-method
analysis took 46.004s. Producer time
includes statistics, ranking, evaluation, writes and internal reconstruction,
not fit-only time. Earlier ALS+popularity and History commands measured about
104.984s and 72.844s with different stage scopes. These are local end-to-end
measurements, not a controlled algorithm-speed or scalability benchmark.
No peak-RAM, worker-scaling or cloud performance claim follows from row guards.

Read-back verifies sufficient statistics against training data, reconstructs
neighbors/diagnostics/predictions from persisted statistics, and recomputes
per-user/aggregate metrics. The 20 November implementation record reports 398
regression tests and nine additional delivery-control tests passed separately;
these are historical checks, not a new full-suite run for this narrative review.
A clean M2 receiver also completed
fresh producer/read-back/table comparison. M3 subsequently replayed canonical
History 07/01 and ItemKNN 04/01, and M2-06 accepted their exact run identities;
the producer's old evidence snapshots retain their original pending status.

### E2: fixed preparation workload, one versus two local task threads

E2 is a separate local systems experiment, not a comparison of model training
speeds. The unchanged preparation source is `9ed413c`, with measurement helpers
`ca0d2a0`, using the same 60,925-event H02 v5 input in 180 selected Parquet files
(6,945,293 bytes). Both arms fix default parallelism 4, SQL shuffle partitions 4,
AQE disabled, UTC and a verified 1 GiB JVM maximum heap. The profile deliberately
differs from original H03 defaults; it does not make every stage four-partitioned.

Two preflights were excluded, followed by eight fresh-container/JVM measurements
in order A B B A B A A B, where A=local[1] and B=local[2], with 45 seconds before
each timed command. All five tables from all ten executions matched H03.

| Setting | n | Complete stage call C, median (min–max), s | Full command W, median (min–max), s | Median per-run outside-stage share |
|---|---:|---:|---:|---:|
| `local[1]` | 4 | 64.85 (63.79–66.30) | 69.64 (68.75–70.98) | 6.88% |
| `local[2]` | 4 | 44.85 (44.54–44.95) | 49.75 (49.47–50.00) | 9.97% |

The ratio of medians is 1.446× for C (30.85% lower time) and 1.400× for W
(28.56% lower). C surrounds the whole preparation call after Spark is ready;
W surrounds the full Docker command. The historical receipt timer R ends before
late validation/publication and is not C. `(W−C)/W` is the outside-call interval
share, not fixed startup overhead or Amdahl's serial fraction. Only 7–10% of wall
time lies outside the call in these observations; internal overhead is not
separately profiled. An overhead-dominates explanation is not established.

![E2 individual stage-call and command times; lines are medians](figures/e2_preparation_threads_20261122.png)

The [E2 evidence and limitations](e2_preparation_results_20261122.md) document
Balanced power mode, uncontrolled background load, permitted OS caches and
unmeasured temperature/frequency. Four repetitions per setting are descriptive;
min–max ranges are not confidence intervals. The user-bootstrap analysis above
does not apply to runtime. Peak RAM is unavailable, and local task threads are
not worker nodes. Neither these timings nor the row guards establish full-data,
cloud or multi-node scalability.

## Limitations

The selected 78-user, 100-label warm cohort is small and sparse, with 8,048
single-user items (71.9% of the catalog). It does not establish representativeness
of the full source or deployment traffic. Cold-user/item exclusions restrict
coverage of the business problem. Bootstrap intervals do not incorporate
training randomness, sampling-policy choices, cohort selection or repeated
development decisions. Holdout aggregates were examined for EDA and resource
sizing, and baseline results were known before this extension. There is no
untouched final-test result here.

Only one binary, peer-only ItemKNN configuration was evaluated. Differences
from ALS/history can reflect binary versus weighted signals, neighborhood size,
LSO and fallback as well as model family; they cannot be attributed solely to
sparsity or to neighborhood versus latent-factor learning. Recommendation
scores are method-specific and should not be compared numerically across
methods. Coverage measures distinct catalog reach, not semantic diversity,
novelty, online discovery, revenue or recommendation causality. Unmatched purchase
labels are not proof that an unobserved recommendation was disliked. Serving all
training users, cold-start deployment, paid cloud execution and full-source
scaling are outside these outputs. Independent M3 replay and M2 technical ACK
are now recorded; final narrative/team acceptance is a separate workflow gate.

E2 measures one small preparation workload on one laptop, with four runs per
setting. Its fixed execution profile, fragment count, cache/scheduler conditions
and background load limit transfer to other workloads. It does not identify a
serial fraction, an isolated bottleneck or a general speedup law.

## Reproducibility and assistance disclosure

ItemKNN execution source: `c7a0158b07e7181cf2f1ce2e2f01fc71e2886c4c`. The exact configuration, commands, seven
Parquet tables, manifests, analysis and verification tools are referenced in
[the technical handoff](item_knn_v5_20261120.md). Original baseline and History
source identities remain in their historical receipts. The current
[M2-06 ACK](evidence/m2_added_methods_acknowledgement_20261123.md) and
[24 November report review](report_review_20261124.md) are separate records,
not edits to old receipt flags. AI assistance contributed implementation, fixture
design, evidence checking and draft revision. Programmatic verification checks
specific properties; project owners retain responsibility for the final narrative,
team acceptance and submission.
