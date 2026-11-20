# Three-Method Recommendation Experiment: Methods, Results, and Limitations

**M2 contribution for report integration — 20 November 2026.** The original
ALS/popularity baseline is retained unchanged. The added weighted-history
method has now been generated and validated by M2 from committed source.
M1's v5 data/cohort acknowledgement is recorded; M3's independent rerun and
acknowledgement of this added method remain pending. This status note is
separate from the manuscript below.

## 1. Methods

### 1.1. Objective, cohort, and chronological split

The experiment compares implicit ALS, a weighted-history heuristic, and a
non-personalized weighted-popularity baseline for predicting future purchases by known
users. We use the H02 v5 development cohort supplied by the data pipeline. Its
history-preserving user-hash selection retains whole user histories within the
declared study window, rather than a prefix of event rows. V5 retains selected
users from the larger v4 cohort to satisfy the declared execution budget.

All timestamps are interpreted in UTC. Training uses
`[2019-10-01, 2019-11-01)`, and development holdout uses
`[2019-11-01, 2019-11-15)`, with inclusive starts and exclusive ends. Holdout
purchases supply evaluation labels and do not enter model training, preference
aggregation, or train-catalog construction. Data dated 15 November onward is
outside this experiment's train and evaluation windows.

| Quantity | Observed value |
|---|---:|
| Selected raw events / duplicates removed / quarantined events | 60,983 / 58 / 0 |
| Silver events | 60,925 |
| Train / development-holdout events | 38,140 / 22,785 |
| Positive train users / candidate items | 2,697 / 11,188 |
| Distinct positive train user-item interactions | 21,331 |
| Raw purchase-label users / excluded users | 159 / 81 |
| Frozen evaluation users / eligible purchase-label pairs | 78 / 100 |

### 1.2. Interaction preparation and evaluation population

For each training user-item pair, the input strength is

$$
r_{ui} = \sum_{e\in E_{ui}^{\mathrm{train}}} w(e),
\qquad
w(\mathrm{view})=1,\quad w(\mathrm{cart})=3,\quad
w(\mathrm{purchase})=5,\quad w(\mathrm{remove\_from\_cart})=0.
$$

Only positive strengths create interactions and ID mappings. Raw user/product
IDs are mapped deterministically to integer indices using sorted training IDs.
The candidate catalog consists of every item with a positive train interaction.
For each known training user, relevant labels are distinct holdout-purchased
items belonging to that catalog. The evaluation population contains known users
with at least one such label and is frozen before joining model predictions.

There are 212 distinct raw holdout purchase pairs. Pair-level cold-user and
cold-item exclusions number 83 and 41, with 12 pairs in both categories, leaving
100 eligible pairs: `212 - (83 + 41 - 12) = 100`. The resulting 78-user population
is therefore conditional on warm-user and train-catalog eligibility. These
eligibility exclusions are distinct from missing predictions among eligible
users, which are retained with zero contribution. Previously interacted items
remain eligible; neither method applies a seen-item exclusion filter.

### 1.3. Recommendation methods

**Implicit ALS.** We use Spark's implicit-feedback alternating least squares,
following the preference/confidence distinction of
[Hu, Koren, and Volinsky (2008)](https://yifanhu.net/PUB/cf.pdf). For non-negative
input strengths, observed pairs indicate binary preference, while their
magnitudes increase confidence: `p_ui = 1` for `r_ui > 0`, otherwise zero, with
`c_ui = 1 + alpha*r_ui`. Users and items are represented by latent vectors;
their dot product provides the ranking score. Alternating updates learn these
vectors under regularization. Scores are not calibrated purchase probabilities.

The fixed configuration uses rank 8, ten iterations, `regParam=0.1`, `alpha=40`,
seed 42, two user blocks and two item blocks, without non-negative constraints.
Spark applies its own ALS-WR regularization scaling; the parameter is interpreted
according to the [Spark 3.5.3 implementation documentation](https://github.com/apache/spark/blob/v3.5.3/docs/ml-collaborative-filtering.md).
Parameters were held fixed; no holdout-driven hyperparameter search was run.

**Weighted popularity.** For each candidate item, the baseline score is the sum
of its positive training strengths across users, `s_i = sum_u r_ui`. Items are
ranked by this global score, yielding the same top-ten list for every requested
user. It uses the same event weights and train catalog as ALS, but does not
learn user-specific factors. It is a reference baseline, not a mathematical
lower bound on other methods.

**Weighted user history with popularity fallback.** The additional method ranks
each user's positive train interactions by aggregated preference descending,
breaking ties by ascending raw product ID. It retains the first effective K
items and fills any remaining positions from the existing global popularity
list, removing history duplicates. Let effective K be m. A history item at rank
r receives ordinal score `2*m-r+1`; a fallback item at its global popularity
rank r receives `m-r+1`. These separate ranges preserve history priority and
the shared score-descending ranking contract. They are not probabilities or
the original preference magnitudes.

The global top m provides enough fallback: a history containing h<m distinct
items removes at most h of those m, leaving at least m-h candidates. Training
preferences contain no event timestamps or transitions, so this is a weighted
history heuristic, not a recency or conversion-funnel model. The method was
added after the initial baseline; its fixed policy was declared before M1's
smoke and was unchanged for M2's producer run. No parameter search was performed.

### 1.4. Generation scope and resource controls

All three methods use the same complete training population and generate for
all 78 frozen evaluation users with the full 11,188-item train catalog. The
historical ALS run scored 872,664 pairs in 44 blocks, with at most 19,968 pairs
in one block. Its 780 retained entries are ranking outputs, not the number of
pairs evaluated. Generating ALS predictions for all 2,697 train users would
instead imply 30,174,036 scoring pairs.

History processing uses prepared train interactions and a bounded global
popularity list. It does not exhaustively score users against the catalog.
Its `candidate_pairs=872664` is a conservative admission guard, while
`fallback_pairs=780` counts the pre-deduplication top-K expansion. The limits
remain 100,000 train interactions and 1,000,000 candidate pairs. Neither these
counts nor block sizes establish a measured speedup or scalability result.

### 1.5. Ranking and metrics

K is fixed at 10. Each list contains distinct candidate items in descending
score order, with ascending raw product ID as the tie-breaker. All three methods
use the same frozen users, labels, catalog, repeat policy, and evaluator.

Let `L_u` be user u's eligible relevant-item set, `q_ur` the item at rank r,
and `h_ur` indicate whether that item belongs to `L_u`. The implemented metrics
are

$$
P_u(r)=\frac{\sum_{j=1}^{r}h_{uj}}{r},\qquad
AP_u@K=\frac{\sum_{r=1}^{K}h_{ur}P_u(r)}{\min(K,|L_u|)},
$$

$$
MAP@K=\frac{1}{|U_{\mathrm{eval}}|}\sum_u AP_u@K,\qquad
Recall@K=\frac{1}{|U_{\mathrm{eval}}|}\sum_u
\frac{\sum_{r=1}^{K}h_{ur}}{|L_u|}.
$$

The formula treats absent ranks as non-hits. Missing prediction lists contribute
zero without shrinking the 78-user denominator. Recall is a macro-average over
users, rather than recovered pairs divided by the 100 labels. Catalog coverage
is the number of distinct items recommended across evaluation users divided by
11,188; coverage percentages below equal 100 times that ratio.

### 1.6. Execution, persistence, and reproduction

The original H03 producer run used source `9ed413c`. M2's additive history run
used committed integration source `959b812c8c51551c9d0dd4928d03e70bb8e7449c`
and reused the exact H03 preparation manifest; preparation and ALS/popularity
were not rerun. Both used Python 3.11.14, Java 11.0.29, Spark 3.5.3, UTC,
`local[2]`, a 1g driver setting, and four shuffle partitions. M2 recorded the
same runtime image ID for both runs. This is one machine with two local
threads; the driver setting is not total container memory consumption.

Each stage publishes a receipt only after output validation. A separate
history read-back command reloaded predictions and recomputed every scalar
and per-user metric with the shared evaluator. The three-method analysis also
checked all 78 users' metrics against the persisted ordered lists.

M3 previously reran the original ALS/popularity baseline, with matching ordered
lists and no comparator differences at absolute metric tolerance 1e-6. M1 has
accepted the v5 data/cohort scope, and the user confirmed sending M2's baseline
ML acknowledgement. Independent M3 execution and acknowledgement of the added
history method remain pending; baseline H04 does not cover this extension.

## 2. Results and discussion

### 2.1. Aggregate quality and catalog reach

| Method | MAP@10 | Recall@10 | Catalog coverage@10 (%) | Missing prediction users |
|---|---:|---:|---:|---:|
| Implicit ALS | 0.112444037 | 0.244658120 | 1.519485 | 0 |
| Weighted popularity | 0.100630851 | 0.247863248 | 0.089381 | 0 |
| Weighted history + popularity | 0.186342593 | 0.341346154 | 3.316053 | 0 |

All methods returned ten distinct recommendations for every evaluation user:
78 lists and 780 entries per method, with no missing prediction users.
Weighted history has the highest observed MAP and macro Recall on this cohort;
its absolute gains over ALS are
0.073899 and
0.096688,
respectively. These are descriptive development results, not significance or
general superiority claims. The original two baseline rows are unchanged.

History recommends 371 distinct catalog items, compared with 170 for ALS and
ten for global popularity. The same denominator of 11,188 is used throughout.
With 78 users and K=10, coverage cannot exceed 780/11,188, or 6.971755%.
Catalog reach does not establish relevance, semantic diversity, discovery,
long-tail value, or revenue lift.

### 2.2. User outcomes and the history/fallback contribution

| Method | Users with a hit | Zero-hit users | Recovered label pairs | Distinct recommended items |
|---|---:|---:|---:|---:|
| Implicit ALS | 21 | 57 | 22 | 170 |
| Weighted popularity | 21 | 57 | 21 | 10 |
| Weighted history + popularity | 31 | 47 | 32 | 371 |

Compared with ALS, history succeeds for 14 users where ALS has no hit, while
ALS succeeds for four users where history has no hit; both succeed for 17 and
both fail for 43. The corresponding hit-overlap counts against popularity are
also 14, four, 17 and 43. Per-user AP is higher for history than ALS on 23 users,
lower on seven and equal on 48. Against popularity, history AP is higher on 20,
lower on 13 and equal on 45. Thus the aggregate improvement does not mean every
user receives a better ranking.

Of the history method's 780 entries, 460 come from users' own train histories
and 320 from popularity fallback; 50 users need at least one fallback item.
It recovers 24 labels through history and eight through fallback. Thirty of
the 100 eligible labels were present in users' train histories, so the allowed
repeat-item objective is material to interpretation. These counts describe
where hits occur, not a causal effect of recommendations.

Recall is a macro-average over 78 users. The 32 recovered label pairs therefore
do not imply Recall@10=0.32: users have different label counts and equal weight.
For the original baseline, ALS recovers 22 pairs versus popularity's 21, yet
popularity has slightly higher macro Recall. There are 65 users with one label,
nine with two, three with three, and one with eight.

### 2.3. Traceable success and failure examples

The following are the first four frozen evaluation users in ascending user
index, matching the earlier baseline report. This convenience selection is
illustrative, not representative or chosen to favour the added method. Full
ordered raw product IDs and per-user metrics are retained in the evidence.

- **A — fallback hit moved down.** User `512858162` has relevant item `1004870`
  outside their four-item train history. ALS misses it, popularity ranks it
  sixth (AP=0.166667), and history ranks it tenth (AP=0.1). Popularity and
  history both have recall 1; history priority delays this fallback hit.
- **B — equal recall, worse history ranking.** User `512888535` has labels
  `1004767` and `5801388`, neither in their eight-item train history. All
  methods retrieve only `1004767`: rank 1 for ALS, rank 2 for popularity,
  and rank 9 for history. Recall is 0.5 for each, while AP is 0.5, 0.25,
  and 1/18=0.055556 respectively.
- **C — successful history priority.** User `512948448` has relevant item
  `1002544` in their ten-item positive train history. History ranks it first
  (AP=1, recall=1), ALS fourth (AP=0.25, recall=1), and popularity misses it.
  A previous interaction does not establish that the user had purchased it.
- **D — all methods miss.** User `513250859` has relevant item `6902789`
  outside their three-item train history. None retrieves it; AP and recall
  are zero. Warm eligibility and complete lists do not guarantee relevance.

### 2.4. Observed workload and runtime

| M2 producer stage | Receipt duration (s) | Command wall time (s) |
|---|---:|---:|
| Original preparation | 35.554 | 50.128 |
| Original ALS + popularity comparison | 90.222 | 104.984 |
| Added history + popularity stage | 62.039 | 72.844 |

The original stages were reused, not rerun to create the third row. The
comparison duration includes both original methods, validation and I/O;
the history duration includes ranking, evaluation, validation and I/O. Neither
is a fit-only timer. Command wall times include startup and surrounding
overhead. The separate history read-back command took 51.668 s.
Different stage contents and single observations preclude a speedup or
scalability conclusion. Peak RAM was not measured. M3's original baseline
rerun does not supply a timing observation for the added method.

## 3. Limitations

1. **Small, conditional evaluation population.** The 78 warm users and 100 labels
   exclude cold entities and users without eligible purchases. The results do
   not estimate quality for all 3,693 selected users or for new users/items.
   Most evaluation users have one label, and 47 users have no hit from the history
   method. The observed differences remain descriptive without significance or
   confidence-interval analysis.
2. **Sparse training and fixed modelling choices.** Only 21,331 of 30,174,036
   possible train user-item pairs are positive: 99.929307% are unobserved.
   Unobserved interactions are not verified dislikes, and event weights are a
   fixed modelling assumption. The experiment does not establish the optimal
   rank, regularization, weighting scheme, or ranking method.
3. **Development-holdout exposure.** Aggregate holdout statistics informed cohort
   sizing and were inspected during EDA. There was no model hyperparameter
   search, but the evaluation window was not untouched. Reproducing the same
   frozen experiment does not turn it into an independent final test. Data from
   15 November onward was not evaluated in this workflow.
4. **Repeat-item and proxy-label scope.** Previously interacted items remain
   eligible; 30 of 100 relevant pairs appeared in the user's own train history.
   The task mixes future purchases of seen and unseen items, rather than testing
   only new-item discovery. Views and carts are noisy preference proxies;
   offline purchases do not show that recommendations caused purchases.
5. **Bounded subset and system evidence.** The history-preserving hash cohort
   and temporal coverage do not prove full-source representativeness. Only three
   recommendation methods were compared. Local workload/resource observations
   do not validate cloud operation, production serving, total-memory safety at
   larger scale, or distributed scaling. Higher catalog coverage is not a
   direct measure of semantic diversity, long-tail quality, or revenue lift.

6. **Extension selected after baseline inspection.** The history method was
   added after the baseline and development EDA. Its policy remained fixed
   before the added runs, but this is not a preregistered blind comparison.
   High results under a repeat-item objective do not establish new-item
   discovery or performance on an untouched final test. Independent replay
   verifies reproducibility, not statistical independence or generalization.

## Evidence and references for integration

- [M2 extension H03/H04 handoff](history_popularity_v5_20261120.md).
- [Exact metrics, examples and provenance](evidence/history_popularity_v5_20261120.json).
- [Original H03 producer evidence](evidence/h03_v5_20261119.json).
- Implementation: [history ranking](../../src/models/history_popularity.py),
  [stage and validator](../../src/models/run_history_popularity.py),
  [read-back](../../src/models/read_history_popularity.py),
  [evaluator](../../src/models/ranking.py), and
  [fixed config](../../configs/history_popularity.yaml).
- [M1 v5 data acknowledgement](../person1/preparation/reproduction/h04_m1_acknowledgement_20261119.md).
- Hu, Y., Koren, Y., and Volinsky, C. (2008). *Collaborative Filtering for Implicit
  Feedback Datasets*. ICDM, pp. 263–272. [DOI](https://doi.org/10.1109/ICDM.2008.22),
  [author-hosted paper](https://yifanhu.net/PUB/cf.pdf).
- Apache Software Foundation. *Spark 3.5.3: Collaborative Filtering*.
  [Versioned official documentation](https://github.com/apache/spark/blob/v3.5.3/docs/ml-collaborative-filtering.md).

**M3 integration note (outside the manuscript).** This is the current
three-method contribution; retain the original two-method report as historical
evidence. Merge Sections 1–3 and preserve percentage-versus-fraction units,
macro-recall denominators, fixed scope and holdout disclosure. The new method
has an actual M2 producer run and separate read-back. M3's new independent
run/ACK remains pending and must not be inferred from the original H04 or the
comparator's same-run control. Preserve immutable receipts and historical
source SHAs. ItemKNN is not part of these results.
