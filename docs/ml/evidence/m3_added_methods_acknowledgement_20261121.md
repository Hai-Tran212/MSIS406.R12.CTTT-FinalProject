# M3 added-methods technical acknowledgement

**Date:** 21 November 2026
**Owner:** M3
**Scope:** corrected History + Popularity overlay and independent M3 replay

## Result

The corrected M2 History package resolves the 38-file delivery gap reported by
the first ItemKNN receiver. The sidecar checksum matches the ZIP, all 38
previously missing URIs are present, and the canonical History replay completed
from the accepted H03 preparation namespace.

The M3 History replay, persisted read-back and producer comparison all passed:

- run: `m3-history-popularity-v5-rerun-20261121-07`, attempt `01`;
- source: `959b812c8c51551c9d0dd4928d03e70bb8e7449c`;
- preparation manifest SHA-256:
  `a49cf4560fa80e207584fbca9ba88f3e6e395253395e3a1b6df48d1a97c76fdd`;
- corrected History overlay SHA-256:
  `56c0397ac0fbe3659ebb7ab03112151d6d9cef1e020f2e873980a60b34b1ccb2`;
- 78 evaluation users, 100 labels, 11,188 candidates, `K=10`;
- MAP@10 `0.1863425925925926`;
- Recall@10 `0.34134615384615385`;
- coverage@10 `0.03316052913836253`;
- missing prediction users: `0`;
- comparator differences: `[]`;
- metric tolerance: `1e-6`;
- `model_refitted=false`;
- `same_run_control=false`.

The independent ItemKNN replay remains PASS with the existing seven-table
semantic comparison. The corrected History overlay also makes its declared
522-input delivery complete locally.

## Evidence

- Replay manifest:
  `artifacts/m3-history-popularity-v5-rerun-20261121-07/run_id=m3-history-popularity-v5-rerun-20261121-07/stage=history_popularity_development/attempt_id=01/manifest.json`
- Persisted read-back:
  `artifacts/m3-history-popularity-v5-rerun-20261121-07/readback-01.json`
- Producer comparison:
  `artifacts/m3-history-popularity-v5-rerun-20261121-07/rerun-comparison.json`
- Full command receipt:
  `artifacts/m3-history-popularity-v5-rerun-20261121-07/commands.json`
- Corrected M2 overlay:
  `artifacts/handoffs/handoff-20261121/m2-history-popularity-v5-20261120.zip`
- Consolidated evidence:
  `docs/ml/evidence/m3_additional_methods_replay_20261121.json`

## Acceptance boundary

This acknowledgement records M3 technical execution and delivery verification.
It does not set `official_comparison=true` or
`consumer_acceptance=accepted`. M2 must review ML semantics, denominator,
tolerance and ranking interpretation; M1 must confirm the corrected handoff
against the accepted data scope. No cloud, final-test or production-serving
claim is made.
