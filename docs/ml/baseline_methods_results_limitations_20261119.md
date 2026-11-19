# Baseline Recommendation Experiment: Methods, Results, and Limitations

**M2 contribution for report integration — 19 November 2026.** This document
contains the completed baseline sections for M3 to integrate. M3 supplied a
technically passing H04 independent rerun; M2 reviewed the receipts as accepted,
and the user confirmed sending the M2 acknowledgement to M3. Explicit M1
confirmation of the official development cohort is not present in the reviewed
materials. This integration-status note is separate from the manuscript below.

## 1. Methods

### 1.1. Objective, cohort, and chronological split

The experiment compares personalized implicit-feedback recommendation with a
non-personalized popularity baseline for predicting future purchases by known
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

### 1.4. Generation scope and resource controls

Both methods are fitted or constructed from the complete training population.
Recommendation generation is restricted to all 78 frozen evaluation users,
while retaining all 11,188 candidates. Exhaustive ALS scoring therefore examines
`78 * 11,188 = 872,664` pairs. Requesting predictions for all 2,697 train users
would instead imply 30,174,036 scoring pairs; this counterfactual count is not
the number of rows materialized during model fitting.

The exact block scorer processed 44 blocks, with at most 19,968 scored pairs in
one block and 780 retained top-K entries. Limits remained 100,000 positive
training interactions and 1,000,000 scoring pairs. Generation scope reduced
requested prediction work without reducing training users, evaluation users,
labels, or the candidate catalog. These are workload counts, not a measured
speedup or multi-node scaling result.

### 1.5. Ranking and metrics

K is fixed at 10. Each list contains distinct candidate items in descending
score order, with ascending raw product ID as the tie-breaker. ALS and popularity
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

### 1.6. Execution and independent reproduction

The M2 producer run used source `9ed413c`, Python 3.11.14, Java 11.0.29 and
Spark 3.5.3 in Docker, with `local[2]`, UTC, a 1g driver-memory setting and four
shuffle partitions. This is a single-machine execution with two local threads.
The driver setting is not a measurement or cap of total Docker memory use.

The pipeline persisted preparation tables, the ALS model, predictions and
per-user metrics. Owner checks reloaded factors and recomputed metrics from
persisted predictions. M3 subsequently ran fresh preparation and model fitting
from the same source and received input overlay in a distinct H04 namespace.
Returned receipts report matching preparation semantics and ordered item lists,
with no comparator differences at absolute metric tolerance `1e-6`. This tests
technical reproducibility on the same data, not generalization to new data.

## 2. Results and discussion

### 2.1. Aggregate quality and catalog reach

| Method | MAP@10 | Recall@10 | Catalog coverage@10 (%) | Missing prediction users |
|---|---:|---:|---:|---:|
| Implicit ALS | 0.112444037 | 0.244658120 | 1.519485 | 0 |
| Weighted popularity | 0.100630851 | 0.247863248 | 0.089381 | 0 |

Both methods returned ten recommendations for every evaluation user: 78 lists,
780 entries, and zero missing prediction users per method. ALS increased MAP@10
by 0.011813, while its Recall@10 was lower by 0.003205. ALS covered 170 distinct
items, compared with ten for the global popularity list. The higher catalog
reach does not itself establish relevance, long-tail discovery, or business
value. With 78 users and K=10, even entirely disjoint lists could cover at most
780 items, or 6.971755% of this catalog.

### 2.2. Paired user outcomes

| Per-user outcome at K=10 | Users |
|---|---:|
| At least one hit from both methods | 12 |
| At least one hit from ALS only | 9 |
| At least one hit from popularity only | 9 |
| No hit from either method | 48 |

Each method achieved at least one hit for 21 users and zero hits for 57 users,
although nine successful users differed in each direction. Thus complete list
generation should not be confused with accurate recommendations for all users.
Per-user AP was higher for ALS on 15 users, higher for popularity on 12, and
equal on 51. These descriptive counts do not establish statistical significance.

ALS recovered 22 eligible purchase pairs and popularity recovered 21. Nevertheless,
popularity had slightly higher macro Recall@10 because users receive equal
weight despite different label counts: 65 users have one label, nine have two,
three have three, and one has eight. Recovering one additional label contributes
`1/8` recall for the last user but `1` for a one-label user. Pooled hit totals
therefore need not rank methods in the same order as the official macro metric.

### 2.3. Traceable success and failure examples

We inspect the first four frozen evaluation users in ascending mapped user
index. This deterministic convenience selection was checked against the
persisted tables and is illustrative, not a representative subsample. Product
IDs are identifiers, not inferred product names or explanations of intent.

- **A — popularity hit, ALS miss.** User `512858162` has relevant product
  `1004870`. Popularity places it at rank 6, giving `AP@10=1/6=0.166667` and
  `Recall@10=1`; ALS has no hit in its top ten, giving zero for both. The user
  has four distinct positive train items, and this target was not among them.
- **B — same hit, different ranking.** User `512888535` has two relevant products,
  `1004767` and `5801388`. Both methods retrieve only `1004767`, so each has
  recall 0.5. ALS places it first, giving AP 0.5; popularity places it second,
  giving AP 0.25. This illustrates why equal recall need not imply equal AP.
- **C — ALS hit on a previously interacted item.** User `512948448` has relevant
  product `1002544`, ranked fourth by ALS and absent from popularity's top ten.
  ALS AP is 0.25 and recall is 1; popularity scores zero. The product appears
  in this user's positive train history, which is permitted by the protocol.
  This is evidence of a seen-item hit, not proof that a prior purchase occurred.
- **D — both methods miss.** User `513250859` has relevant product `6902789`;
  neither method retrieves it. Both AP and recall are zero. This is an eligible
  warm-user case with three distinct train items, showing that warm eligibility
  and complete output lists do not guarantee a hit.

These cases illustrate the metric behaviour and differing rankings. They do
not establish causal explanations for why a user purchased a product.

### 2.4. Observed workload and runtime

| Stage | M2 receipt duration (s) | M3 receipt duration (s) | M2 command wall time (s) | M3 command wall time (s) |
|---|---:|---:|---:|---:|
| Preparation | 35.554 | 32.647 | 50.128 | 48.488 |
| ALS + popularity comparison | 90.222 | 75.166 | 104.984 | 90.945 |

Receipt durations are stage-level observations; command wall times also include
runtime startup and surrounding command overhead. The comparison stage includes
both methods, validation and I/O, so these numbers are not ALS-only training or
separate per-model timings. There is one producer run and one independent
reproduction observation, with no controlled resource benchmark or repeated-run
uncertainty estimate. Their difference does not demonstrate a speedup, a faster
machine, or multi-node scalability. Peak RAM was not measured.

## 3. Limitations

1. **Small, conditional evaluation population.** The 78 warm users and 100 labels
   exclude cold entities and users without eligible purchases. The results do
   not estimate quality for all 3,693 selected users or for new users/items.
   Most evaluation users have one label, and 48 users have no hit from either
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
   and temporal coverage do not prove full-source representativeness. Only two
   recommendation methods were compared. Local workload/resource observations
   do not validate cloud operation, production serving, total-memory safety at
   larger scale, or distributed scaling. Higher catalog coverage is not a
   direct measure of semantic diversity, long-tail quality, or revenue lift.

## Evidence and references for integration

- [Machine-readable report evidence and full example rankings](evidence/baseline_report_20261119.json).
- [H03 producer declaration](h03_v5_baseline_20261119.md) and
  [H03 exact metrics/provenance](evidence/h03_v5_20261119.json).
- Implementation: [preparation](../../src/models/preparation.py),
  [ALS](../../src/models/als.py), [weighted popularity](../../src/models/popularity.py),
  [ranking evaluator](../../src/models/ranking.py), and
  [fixed comparison config](../../configs/als_eval_only.yaml).
- Hu, Y., Koren, Y., and Volinsky, C. (2008). *Collaborative Filtering for Implicit
  Feedback Datasets*. ICDM, pp. 263–272. [DOI](https://doi.org/10.1109/ICDM.2008.22),
  [author-hosted paper](https://yifanhu.net/PUB/cf.pdf).
- Apache Software Foundation. *Spark 3.5.3: Collaborative Filtering*.
  [Versioned official documentation](https://github.com/apache/spark/blob/v3.5.3/docs/ml-collaborative-filtering.md).

**M3 integration note (outside the manuscript).** Merge Sections 1–3 into the
shared methods/results/limitations chapters and renumber tables/equations as
needed. Keep coverage percentages distinct from the raw 0–1 values in JSON.
Retain the macro-recall denominator, cold exclusions, timing scopes and holdout
disclosure. H04 receipts belong to run `m3-h03-v5-rerun-20261119-02`, attempt `01`,
source `9ed413c`; the supplied comparator and owner-readback have been reviewed
by M2. M3's model/Parquet payloads were not reread on M2. The user's confirmation
that the accepted M2 ACK was sent does not replace M1's official cohort decision
or a separate team acceptance record. Keep original H03/H04 receipts immutable.
Additional methods, if supplied by M1 later, require actual new outputs and
updated H03/H04; they are not included in these baseline results.
