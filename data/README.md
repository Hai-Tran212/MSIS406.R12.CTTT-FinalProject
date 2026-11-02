# Local data

- `raw/`: original dataset; preserve source bytes and checksums.
- `samples/`: deterministic development samples, with selection policy in a manifest.
- Generated outputs belong in `artifacts/`.

Only this README and empty-directory markers are versioned. Real data is shared through approved GCS locations, not Git. Synthetic contract fixtures should live under `tests/fixtures/` when their owning members implement them.
