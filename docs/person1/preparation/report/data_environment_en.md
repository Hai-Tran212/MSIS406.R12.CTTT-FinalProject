# Data and execution environment — M1 report draft

Draft for M1-08/F06. This text describes the implemented data workflow.
The current data figures are kept in the [v5 appendix](cohort_v5_en.md), with
the [v3 appendix](cohort_v3_en.md) retained as history. Model results await
v5 comparison outputs, so the data section can be assembled independently.

## Data source and task

The project uses the October and November 2019 files from the Kaggle dataset
*eCommerce Behavior Data from Multi-Category Store*. Each event contains a
timestamp, event type, product ID, category ID, category code, brand, price,
user ID and source session. The task is offline future-purchase recommendation
for users with known training history, evaluated on a chronological
development holdout.

The local source files occupy approximately 14.68 GB in decimal units.
This describes source volume, not the volume used for model training.
The workflow processes a selected user cohort and records source, selected
events, accepted Silver events and training interactions separately.

## Cohort construction

The existing sampler selects users using a deterministic hash of their
canonical user ID. A versioned policy specifies hash buckets and the
development window. Every selected user's event in that window is retained
from the supplied sources, preserving history rather than taking a file
prefix or truncating users to a row quota.

Sampling policies are recorded before inspecting model quality. Hash sampling
does not by itself establish representativeness. Date, event-type, category
and activity coverage are reported alongside the evaluation population and
cold/excluded counts. The exact policy and any holdout-informed sizing
decisions belong to the appendix for the selected experiment.

## Silver processing and data quality

The CSV-aware ingestion path handles quoted delimiters and embedded newlines.
Structural and field validation separates invalid records into quarantine.
Valid events are typed and normalized; missing category-code and brand values
are represented as `unknown`. A fingerprint of the parsed raw fields is used
to remove duplicate valid events within the input snapshot.

Silver stores one row per valid unique fingerprint, partitioned by UTC event
date. Derived sessions use the existing inactivity rule. The pipeline checks
schemas, counts and output read-back before publishing a completed manifest.
Its reconciliation rule is:

```text
selected raw events = accepted Silver events + removed duplicates + quarantine
```

These checks establish properties of the processed cohort. They do not
establish quality across every record in the original multi-GB source files.

## Local execution and provenance

The shared Docker runtime pins Python 3.11.14, Java 11.0.29 and Spark 3.5.3.
Compose mounts the repository at `/workspace` and declares `local[2]`, a `1g`
driver-memory setting and four shuffle partitions. `local[2]` denotes two
local execution threads; this is not a multi-node scalability experiment.
Configured driver memory is not a measurement or cap of total process memory.

Completed runs retain input, code/config and output references. Retries use
new attempt directories. SHA-256 values identify selected artifacts and
packages within the recorded checksum scope. Original source identity in
the current evidence uses file size/mtime, not complete-source checksums.
Different archive and checkout line endings retain distinct byte identities.

## Reproducibility and limits

The reduced local path reuses `models.prepare_training_data` followed by
`models.run_als`, which compares ALS and weighted popularity. Each method
uses the same protocol, candidates, labels and evaluation population. Input
selection and training mappings retain the existing chronological boundaries.
Missing recommendation lists contribute zero under the shared protocol.

Reproduction instructions must state whether they start from accepted Silver
or also repeat Silver processing from an accepted raw cohort. The current
workflow does not require serving or cloud deployment. Comparison-stage wall
time includes both methods, validation and output I/O; it must not be labeled
as a separate time measurement for either model.

The source represents historical batch behavior, not a live stream. Its
multiple event types/categories still share a tabular event schema. Value
is assessed through offline ranking metrics, without claims of online
conversion or revenue lift. Results remain development chronological holdout
evaluation; a later rerun does not make them an untouched final test.

## Evidence and final assembly

- Data contract: `configs/data_contract.yaml`.
- Protocol/runtime identities: [v5 inventory](../inventory/current_v5.md).
- Producer evidence: [expanded H02 record](../../evidence/h02-expanded-cohort-20261118.json).
- Final assembly: attach the appendix for the selected run and its actual
  comparison outputs; model results and independent rerun evidence are pending.
