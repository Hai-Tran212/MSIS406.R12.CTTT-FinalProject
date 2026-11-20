# Data and execution environment — M1 report contribution

M1-08/F06, updated 20 November 2026. **Data/environment content ready for report
assembly.** The numerical scope is H02 v5. Baseline H03 and M3 H04 evidence
already exist; M2 has now supplied the added History + Popularity producer
results, while M3's replay of that method remains pending. Detailed figures and evidence references
are in the [v5 appendix](cohort_v5_en.md).

## Dataset and study window

The project uses the October and November 2019 CSV files from
[eCommerce Behavior Data from Multi-Category Store on Kaggle](https://www.kaggle.com/datasets/mkechinov/ecommerce-behavior-data-from-multi-category-store).
Their recorded sizes total 14,675,375,250 bytes, approximately 14.68 GB in
decimal units. This is source volume; model training uses a bounded cohort.
The raw contract contains nine fields: event time, event type, product ID,
category ID, category code, brand, price, user ID and source session.

The development window is **[2019-10-01, 2019-11-15) UTC**: 1 October through
14 November inclusive. Training uses [2019-10-01, 2019-11-01), and development
holdout uses [2019-11-01, 2019-11-15). Events on or after 15 November are
excluded from this cohort and from its training, labels and evaluation.
The sampler reads source timestamps to apply this filter; source extraction
is not a claim that no bytes beyond the cutoff were read. No final-test
evaluation was performed.

## Cohort selection and history preservation

The existing sampler selects users by hashing their canonical BIGINT ID
represented as a string. The v4 policy retained residues 0, 500 and 1,000 of
`pmod(xxhash64(user_id_string), 2000)`, with every event of a selected user
inside the development window. V4 produced 134 eligible evaluation users
and 16,058 train candidates, requiring 2,151,772 ALS candidate pairs and
exceeding the unchanged 1,000,000-pair limit.

V5 applied a second declared hash condition, residues 0–59 modulo 101, to
the immutable v4 raw cohort. It retained all development-window events of
each retained user. Existing sampler and Silver code were reused; v5 did
not independently rescan the monthly sources. Parsed-field multiset audits
confirmed the retained histories for all 3,693 selected users. This checks
event-field content and multiplicity, not byte-identical CSV serialization.

The resulting cohort meets the execution budget with 78 evaluation users.
The approximately 100-user target was a planning goal, not a statistical
minimum. Aggregate development-holdout eligibility/workload counts informed
sizing, and the holdout was inspected during EDA. Individual favorable labels
and model-quality metrics were not used to choose retained users. These
decisions must remain disclosed when interpreting development results.

## Silver processing and data quality

The [data contract](../../../../configs/data_contract.yaml) specifies CSV-aware
parsing, typed fields, validation and reconciliation. Quoted delimiters and
embedded newlines are parsed as logical records. Ambiguous structural or
cohort-key errors fail extraction; invalid records reaching Silver are
quarantined under the declared validation rules. IDs must be positive BIGINT
values; timestamps must parse in UTC; prices must be finite and nonnegative.

Silver normalizes missing/blank category codes and brands to `unknown`.
The original source session is retained with a validity flag. Derived sessions
start when a user's inactivity gap is strictly greater than 1,800 seconds;
event fingerprints break timestamp ties. Session identities are reproducible
for the same immutable input snapshot.

A SHA-256 fingerprint of the nine parsed raw fields, before trimming/casting,
identifies exact field duplicates among valid records. Silver has one row
per unique valid fingerprint and is stored as Parquet partitioned by UTC
event date. Output schemas, reconciliation and disk read-back are checked
before publishing a completed manifest:

```text
60,983 selected raw events = 60,925 Silver events + 58 duplicates + 0 quarantine
```

Zero quarantine applies to this selected cohort, not to all source records.
The 93 zero-price events satisfy the existing contract. Normalized non-null
fields do not establish that the original source contained no missing values:
21,184 Silver events have category code `unknown`.

## Temporal preparation and evaluation population

The cohort contains 38,140 training and 22,785 holdout Silver events.
Preparation creates user/item mappings and aggregated preferences from
positive-weight **training** events only. Weights are view/cart/purchase/
remove_from_cart = 1/3/5/0; zero-weight events cannot create training entities.
Training contains 2,697 users, 11,188 candidate items and 21,331 user-item
interactions. The 15,582 products observed across both windows are a different
population from the train-only candidate catalog.

Holdout purchases form 212 distinct user-item label pairs from 267 events.
Eligibility retains known training users with at least one label in the
train catalog, giving 78 frozen evaluation users and 100 eligible pairs.
Of 159 raw purchase-label users, 81 are excluded by eligibility. Cold
diagnostics concern the purchase-label population: 65 users and 40 items
are absent from their respective training mappings. Their pair exclusions
overlap and are reconciled in the appendix.

All methods must retain the same users, labels, catalog and K=10. Repeat
purchases are allowed. Missing recommendation lists contribute zero without
shrinking the evaluation denominator. For the ALS baseline, evaluation-only
generation scores 78 × 11,188 = 872,664 pairs while retaining all training
users/interactions and the full train catalog. Popularity does not require
that exhaustive expansion; the same product is only a conservative admission
guard for the separate History + Popularity stage.

## Local architecture and execution environment

```mermaid
flowchart TD
    A["October and November CSVs"] --> B["v4 user selection, then v5 user retention"]
    B --> C["Silver: validation, exact-field deduplication, sessions"]
    C --> D["Frozen temporal preparation"]
    D --> T["Train preferences and ID mappings"]
    D --> L["Holdout purchase labels and frozen users"]
    T --> R["ALS / weighted popularity / history with popularity fallback"]
    L -. "User IDs only for generation" .-> R
    R --> P["Persisted predictions"]
    T --> E["Shared ranking evaluation"]
    L -- "Labels and user denominator" --> E
    P --> E
```

Labels enter evaluation, not preference fitting or catalog construction.
The additional History + Popularity method reuses these data boundaries.
M2 generated it from the exact H03 preparation at source `959b812`; M1's
persisted-output review matched its metrics and analysis. The added method's
independent M3 replay remains pending.

The Docker runtime pins Python 3.11.14, Java 11.0.29 and Spark 3.5.3.
Compose mounts the selected source root at `/workspace`, uses UTC,
`local[2]`, a `1g` driver-memory setting and four shuffle partitions.
Two local threads are not two worker nodes. Docker host capacity, configured
driver memory and observed peak memory are distinct quantities; peak RAM
was not measured. The appendix distinguishes the M1 and M2 host/image records.

The recorded v5 Silver duration is 82.229 s. H03 preparation and comparison
receipt durations are 35.554 s and 90.222 s, respectively, on their recorded
producer environments. Comparison includes both baseline methods, validation
and output I/O; it is not an ALS-only fit timer. These observations do not
constitute a controlled speedup or scalability experiment. The separate M2
history stage took 62.039 s, including ranking, evaluation, validation and
I/O; it is not a comparable ALS-only fit measurement.

## Data characteristics and interpretation

| Dimension | Evidence in this project | Interpretation limit |
|---|---|---|
| Volume | Two source CSVs total approximately 14.68 GB; selected Silver has 60,925 events | Source volume is not the training volume or a full-source performance benchmark |
| Velocity | Timestamped historical events across 45 active development dates | Processing is batch; no real-time ingestion rate was measured |
| Variety | One tabular schema with identifiers, timestamps, categorical/numeric values and several event types | Multiple fields/categories do not make this a multi-source or unstructured-data experiment |
| Veracity | Contract validation, duplicate removal, explicit missing-value normalization and read-back | Zero cohort quarantine and normalized null counts do not prove global data quality |
| Value | Traceable offline future-purchase ranking under one frozen protocol | Offline ranking/coverage does not establish conversion, revenue or causal impact |

The cohort covers all 45 development dates and 119 category-code groups,
including `unknown`, but these counts do not prove representativeness.
Activity is skewed: the median user has five events, while the 37 most
active users contribute approximately 15.77% of events. Results therefore
describe a small development cohort of warm purchase-label users, not all
visitors, cold users or a general population estimate.

## Reproduction and evidence boundary

H02 data production used source base `6c77ea1` with recorded v4/v5 policy
snapshots. Original H03 and the M3 baseline rerun used execution source `9ed413c`.
Later publishing commits do not replace those historical identities.
Source CSV identity is recorded by size/mtime; checksums bind the selected
artifacts, config snapshots and packages within their stated scope.

Completed attempts are immutable. A retry uses a new namespace. The reduced
baseline path is preparation followed by `models.run_als`, with no serving
or cloud requirement. M1 verified the received H03 outputs without refitting.
M3 supplied independent rerun receipts for
`m3-h03-v5-rerun-20261119-02`, attempt `01`; its comparator reports matching
preparation contents and ordered recommendations, with no differences and
absolute metric tolerance 1e-6. This rerun starts from accepted Silver,
not an independent extraction of the monthly raw files.

M1 accepted the v5 data/cohort scope and the user confirmed sending the
acknowledgement to M3. On 20 November M1 received M2's accepted baseline
review declaration in a file labelled `M2_ACK_DRAFT.txt`; its scope is the
supplied receipts, and delivery/recipient acknowledgement is tracked separately.
The [H04 handoff](../reproduction/h04_draft.md) contains exact commands and
expected baseline results; the [appendix](cohort_v5_en.md) maps every data
table and runtime statement to its evidence. The
[M2 three-method manuscript](../../../ml/three_method_comparison_20261120.md)
now supplies the producer results for the report draft. The
[extension H04](../reproduction/h04_history_popularity_20261120.md) preserves
source `959b812` and expected results for M3's remaining replay.
