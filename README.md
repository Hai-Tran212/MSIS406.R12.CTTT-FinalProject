# E-Commerce Clickstream Processing and Batch Recommendation

## 1. Project objective

This Big Data and Cloud Computing project builds a reproducible batch pipeline
from real e-commerce events to evaluated top-10 product recommendations.
The recommendation task is **future purchases by known users**, including repeat
purchases of previously seen products.

The project investigates two questions:

- **Recommendation quality (E1):** how do weighted popularity, implicit ALS,
  weighted History + Popularity, and binary ItemKNN compare under the same
  temporal split, candidate catalog, labels, and evaluation users?
- **Processing performance (E2):** how does changing Spark task concurrency from
  `local[1]` to `local[2]` affect preparation time on a fixed workload?

The completed experiment runs locally with Docker and PySpark. It produces
cleaned Parquet data, training artifacts, saved recommendations, metrics, and
manifests recording input/configuration identities. The implementation does not
require a public-cloud account, API, or frontend to reproduce these experiments.

```text
Original CSVs -> history-preserving cohort -> validated Silver Parquet
             -> temporal preparation -> four recommendation methods
             -> persisted-output validation and comparison
```

## 2. Dataset

**Source:** [E-commerce behavior data from a multi-category store on Kaggle](https://www.kaggle.com/datasets/mkechinov/ecommerce-behavior-data-from-multi-category-store).
Download and extract `2019-Oct.csv` and `2019-Nov.csv` from this source.
Together, the two local source files used in this project contain
**14,675,375,250 bytes (14.68 GB, decimal)**. Dataset files and generated model
artifacts are excluded from Git; cloning this repository does not download them.

Each event contains a timestamp, event type, product/category identifiers, brand,
price, user identifier, and session identifier. The observed cohort contains
`view`, `cart`, and `purchase` events. This is historical batch processing.

### Cohort and evaluation scope

The experiment uses **H02 v5**, a bounded cohort retaining each selected user's
complete history **within 1 October to 14 November 2019, UTC**. It is selected
in two steps: the [v4 policy](configs/cohort_h02_v4.yaml) hashes user IDs from the
original CSVs, then the [v5 policy](configs/cohort_h02_v5.yaml) retains 60 of 101
user-hash residues from that v4 cohort. V5 must be derived from v4, rather than
applying the v5 policy directly to the original files.

| Quantity | Accepted v5 experiment |
|---|---:|
| Selected raw events | 60,983 |
| Silver events after deduplication | 60,925 |
| Duplicate events removed / quarantined events | 58 / 0 |
| Users in Silver | 3,693 |
| Training events: `[2019-10-01, 2019-11-01)` | 38,140 |
| Development holdout events: `[2019-11-01, 2019-11-15)` | 22,785 |
| Positive training user-item pairs | 21,331 |
| Training users / candidate products | 2,697 / 11,188 |
| Eligible evaluation users / purchase-label pairs | 78 / 100 |

All methods use the same [evaluation protocol](configs/evaluation_protocol.yaml):
weights are `view=1`, `cart=3`, and `purchase=5`; candidate products and ID mappings
come from training data only. Recommendations may include previously seen items.
Missing predictions remain in the evaluation denominator and contribute zero.

The bounded workload is an engineering choice: generating scores for all 2,697
training users against 11,188 products would require **30,174,036 user-item
pairs**. Restricting generation to the frozen 78 evaluation users requires
**872,664 pairs**, within the configured 1,000,000-pair limit. A separate limit
of 100,000 positive training pairs is enforced before model execution.

The cohort covers multiple dates, event types, products, and categories, but
does not establish representativeness of the complete source. Warm evaluation
excludes 112 of 212 distinct holdout purchase pairs involving cold users/items.
Holdout data informed cohort sizing/EDA, so results are **development results**,
not an untouched final-test estimate. See the [v5 dataset evidence](docs/person1/preparation/report/cohort_v5_en.md)
and [four-method analysis](docs/ml/four_method_comparison_20261120.md).

## 3. How to reproduce

### 3.1. Requirements

- Git 2.28+ and Docker Engine/Desktop with **Linux containers** enabled.
- Docker Compose 2.24+ and internet access for the initial image build/download.
- Disk space for the extracted 14.68 GB CSVs, downloaded archives, Docker image,
  and generated outputs. Reference local runs used approximately 8 GB of memory
  available to Docker; this is an observed environment, not a measured minimum.
- Access to the Kaggle dataset for the real-data run. The quick check below uses
  committed synthetic fixtures and needs no dataset download.

The image pins **Python 3.11.14, Java 11.0.29, and PySpark 3.5.3**. Compose uses
`local[2]` and four SQL shuffle partitions. Dependencies and runtime versions are
defined in [the toolchain lock](configs/toolchain.lock.json),
[Dockerfile](docker/Dockerfile), and [Compose configuration](compose.yaml).

### 3.2. Clone, build, and enter the runtime

The four-method implementation described here is on
`m2/m02-evaluation-contract`; the reviewed source snapshot is
`539dea058c99b98e69f331bf7830972aa47bb11b`. The commands select that branch and
record the actual checked-out commit in new run manifests. Existing experiment
receipts retain their original execution identities.

**Windows PowerShell, on the host:**

```powershell
git clone --branch m2/m02-evaluation-contract https://github.com/Hai-Tran212/MSIS406.R12.CTTT-FinalProject.git
cd MSIS406.R12.CTTT-FinalProject
$env:CODE_SHA = (git rev-parse HEAD).Trim()
docker compose build dev
docker compose run --rm --no-deps -e CODE_SHA dev bash
```

**Linux/macOS Bash, on the host:**

```bash
git clone --branch m2/m02-evaluation-contract https://github.com/Hai-Tran212/MSIS406.R12.CTTT-FinalProject.git
cd MSIS406.R12.CTTT-FinalProject
export CODE_SHA="$(git rev-parse HEAD)"
if [ "$(uname -s)" = Linux ]; then
  export LOCAL_UID="$(id -u)" LOCAL_GID="$(id -g)"
fi
docker compose build dev
docker compose run --rm --no-deps -e CODE_SHA dev bash
```

Choose one host block. **Run sections 3.3-3.7 in the same Bash session inside
the container**, starting at `/workspace`. The repository is mounted there, so
files written under `data/` and `artifacts/` remain on the host after exit.
Compose starts the runtime; the commands below explicitly execute each pipeline
stage. `docker compose up` alone does not run this experiment end to end.

### 3.3. Quick environment and protocol check

```bash
set -euo pipefail
export PYSPARK_SUBMIT_ARGS='--driver-memory 1g pyspark-shell'
python scripts/spark_smoke.py
python scripts/validate_ml_fixture.py
RUN_ID="reproduce-v5-$(date -u +%Y%m%dT%H%M%SZ)"
```

Both checks should print `PASS`. The fixture validates temporal preparation and
metric semantics on synthetic examples; it does not train the real-data models
or reproduce the results table. Continue below for the real-data experiment.

### 3.4. Place the source files and rebuild the cohort

On the host, place the extracted CSVs at these repository-relative paths:

```text
data/raw/2019-Oct.csv
data/raw/2019-Nov.csv
```

Inside the container, build v4 from the originals, then v5 from v4:

```bash
python -m ingestion.build_samples --mode cohort \
  --input data/raw/2019-Oct.csv data/raw/2019-Nov.csv \
  --output data/samples --config configs/cohort_h02_v4.yaml \
  --run-id "${RUN_ID}-v4" --attempt-id 01
V4="data/samples/run_id=${RUN_ID}-v4/stage=development_cohort/attempt_id=01"

python -m ingestion.build_samples --mode cohort \
  --input "$V4"/raw/*.csv \
  --output data/samples --config configs/cohort_h02_v5.yaml \
  --run-id "${RUN_ID}-v5" --attempt-id 01
V5="data/samples/run_id=${RUN_ID}-v5/stage=development_cohort/attempt_id=01"
```

The first step scans the original CSVs to retain selected users' histories;
later stages use the bounded cohort. Scan time depends on the host and storage.

### 3.5. Create Silver and prepare training data

```bash
python -m processing.bronze_to_silver \
  --input "$V5"/raw/*.csv --input-manifest "$V5/manifest.json" \
  --output artifacts/reproduce-v5/silver --config configs/data_contract.yaml \
  --run-id "$RUN_ID" --attempt-id 01 --code-sha "$CODE_SHA"
SILVER="artifacts/reproduce-v5/silver/run_id=$RUN_ID/stage=bronze_to_silver/attempt_id=01"

python -m models.prepare_training_data \
  --input "$SILVER/silver" --input-manifest "$SILVER/manifest.json" \
  --output artifacts/reproduce-v5/models --config configs/evaluation_protocol.yaml \
  --run-id "$RUN_ID" --attempt-id 01 --code-sha "$CODE_SHA"
PREP="artifacts/reproduce-v5/models/run_id=$RUN_ID/stage=ml_preparation/attempt_id=01"
```

Preparation writes training interactions, user/item mappings, frozen evaluation
users, and purchase labels. It filters by training time before aggregating
preferences or building mappings. Real final-test partitions are not read by
these development model stages.

### 3.6. Run the four methods

The ALS command runs **both ALS and weighted popularity**. The other two
commands add History + Popularity and ItemKNN using the same preparation.

```bash
python -m models.run_als \
  --input "$PREP" --input-manifest "$PREP/manifest.json" \
  --output artifacts/reproduce-v5/models --config configs/als_eval_only.yaml \
  --run-id "$RUN_ID" --attempt-id 01 --code-sha "$CODE_SHA"

python -m models.run_history_popularity \
  --input "$PREP" --input-manifest "$PREP/manifest.json" \
  --output artifacts/reproduce-v5/models --config configs/history_popularity.yaml \
  --run-id "$RUN_ID" --attempt-id 01 --code-sha "$CODE_SHA"

python -m models.run_item_knn \
  --input "$PREP" --input-manifest "$PREP/manifest.json" \
  --output artifacts/reproduce-v5/models --config configs/item_knn.yaml \
  --run-id "$RUN_ID" --attempt-id 01 --code-sha "$CODE_SHA"
```

Use `als_eval_only.yaml` for this experiment: it generates recommendations for
the 78 evaluation users. The older `als.yaml` generates for all training users
and exceeds the declared scoring-pair budget on v5.

History ranks weighted training preferences and fills remaining slots with
popularity; it has no recency feature. ItemKNN uses binary positive interactions,
leave-scoring-user-out similarity, denominator regularization, and top-50
neighbors after leave-out. These are the fixed implementations being compared.

### 3.7. Validate saved outputs and generate the comparison

```bash
MODEL_ROOT="artifacts/reproduce-v5/models/run_id=$RUN_ID"
BASE="$MODEL_ROOT/stage=als_development/attempt_id=01"
HIST="$MODEL_ROOT/stage=history_popularity_development/attempt_id=01"
KNN="$MODEL_ROOT/stage=item_knn_development/attempt_id=01"
CHECKS="artifacts/reproduce-v5/checks/$RUN_ID"

python -m models.read_history_popularity \
  --manifest "$HIST/manifest.json" --output "$CHECKS/history-readback.json"
python -m models.read_item_knn \
  --manifest "$KNN/manifest.json" --output "$CHECKS/item-knn-readback.json"
python -m models.compare_four_methods \
  --baseline-manifest "$BASE/manifest.json" \
  --history-manifest "$HIST/manifest.json" \
  --knn-manifest "$KNN/manifest.json" \
  --output "$CHECKS/four-method-analysis.json"

python -c 'import json,sys; d=json.load(open(sys.argv[1])); print(json.dumps(d["metrics"], indent=2))' \
  "$CHECKS/four-method-analysis.json"
```

Model stages validate persisted outputs before publishing a completed manifest.
The additional checks above recompute added-method outputs/metrics and compare
all four methods' saved predictions against their reported metrics. A local
rerun is separate from the team's recorded independent consumer replay.

### 3.8. Outputs and expected results

| Location in the new run | Contents |
|---|---|
| `$V5/raw/` and `$V5/manifest.json` | Selected input CSVs and cohort lineage |
| `$SILVER/silver/`, `quarantine/`, `manifest.json` | Validated event Parquet and cleaning counts |
| `$PREP/` | Five prepared tables and preparation manifest |
| `$BASE/` | Reloaded ALS model, ALS/popularity predictions, per-user metrics, `metrics.json` |
| `$HIST/` and `$KNN/` | Added-method predictions, diagnostics/statistics, `metrics.json`, manifests |
| `$CHECKS/four-method-analysis.json` | Four-method metrics, seen/unseen analysis, paired comparisons, illustrative raw product IDs |

With the same source data and configurations, compare the cohort/preparation
counts with section 2 and the following development results. Each method
produced 78 complete lists of 10 distinct products, with no missing lists.

| Method | MAP@10 | Recall@10 | Catalog coverage@10 |
|---|---:|---:|---:|
| Weighted popularity | 0.100631 | 0.247863 | 0.0894% |
| Implicit ALS | 0.112444 | 0.244658 | 1.5195% |
| History + Popularity | 0.186343 | 0.341346 | 3.3161% |
| Binary ItemKNN (LSO) + popularity fallback | 0.034633 | 0.111111 | 3.3518% |

MAP and Recall are macro-averaged over users; catalog coverage is the fraction
of the 11,188 training candidates recommended at least once. History performs
best on this development cohort; this does not establish universal superiority.
See the [full analysis and limitations](docs/ml/four_method_comparison_20261120.md).

New runs have new paths, timestamps, and artifact hashes. Compare semantic
counts, ordered recommendations, and metrics, rather than requiring byte-identical
Parquet files across environments. Keep input/config/code identities with each
result. Attempts are create-only: after failure, use a fresh run ID or attempt
and update downstream paths; retain the failed attempt for diagnosis.

### 3.9. Optional E2 timing reproduction

E2 measures **preparation**, with fresh processes, fixed input/configuration,
two excluded preflights and four measured runs per configuration. The published
median complete-stage time was **64.85 s at `local[1]` versus 44.85 s at
`local[2]` (1.446x)** on one laptop. This is local task-concurrency evidence;
it does not measure model-training speed or multi-node scalability.

Follow the [frozen E2 protocol](docs/ml/e2_preparation_protocol_20261121.md),
[execution profile](configs/experiments/e2_preparation_threads.json), and
[results/evidence](docs/ml/e2_preparation_results_20261122.md). The historical
runner expects the original H03 reference tables, Silver inventory, source
snapshot, and recorded image at the paths/identities in that profile. Those data
artifacts are not included in a Git clone. Restore the matching handoff bundle
before using the runner; newly generated paths above cannot be substituted into
the historical profile without declaring a new campaign.

## 4. Documentation and development checks

- [Four-method methods, results, and limitations](docs/ml/four_method_comparison_20261120.md)
- [Dataset, cohort construction, and EDA evidence](docs/person1/preparation/report/cohort_v5_en.md)
- [Independent replay ML acceptance record](docs/ml/evidence/m2_added_methods_acknowledgement_20261123.md)
- [Team setup and troubleshooting](docs/team_setup.md)
- [Project structure](docs/project_structure.md) and [documentation index](docs/README.md)
- [Contributor workflow](docs/agent_workflow.md) and [repository instructions](AGENTS.md)

Repository documentation/link checks, from the host in Windows PowerShell:

```powershell
powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/verify.ps1 -Scope repo
```

For code changes, use the relevant module scope or `-Scope all` as described in
the contributor workflow. Older phase plans and dated receipts document earlier
states; use the linked four-method analysis and acceptance record for the
current experiment.
