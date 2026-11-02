# Local data

- `raw/`: original dataset; preserve source bytes and checksums.
- `samples/`: deterministic development samples, with selection policy in a manifest.
- Generated outputs belong in `artifacts/`.

Only this README and empty-directory markers are versioned. Real data is shared through approved GCS locations, not Git. Synthetic contract fixtures should live under `tests/fixtures/` when their owning members implement them.

Phase 0 uses `raw/2019-Oct.csv` and `raw/2019-Nov.csv` from the
[Kaggle source](https://www.kaggle.com/datasets/mkechinov/ecommerce-behavior-data-from-multi-category-store).
Keep their original bytes. See the [profiling runbook](../docs/person1/ingestion/runbook.md)
for bounded sample health checks and reproduction commands. Source hashing is opt-in.
