# M3 Evidence Index

| Evidence | Owner | Status | Location |
|---|---|---|---|
| Analytics fixture and boundary tests | M3 | complete | `tests/fixtures/test_silver_analytics_contract.py` |
| Silver readiness validator | M3 | complete | `src/analytics/silver_readiness.py` |
| Analytics contract/config validation | M3 | complete locally; pending M1 review | `src/analytics/contract.py`, `configs/analytics.yaml` |
| BigQuery route and load evidence | M3/M1 | route selected; cloud validation pending | `configs/analytics.yaml`, `docs/decision_log.md` |
| H02 v3 Silver/preparation consumer read-back | M3 | complete technical read-back; comparison cohort decision pending | `artifacts/handoffs/m2-h02-review-20261117-received-01/receiver/artifacts/m2-h02-development/receiver-review-attempt-01.json` |
| H02 v3 EDA/profile review | M3 | complete provisional review; 11 evaluation users / 15 eligible pairs limits conclusion | `artifacts/handoffs/m2-h02-review-20261117-received-01/receiver/artifacts/m2-h02-development/eda/attempt-01/profile.json` |
| H02 v3 ALS vs popularity development comparison | M2/M3 | completed provisional run; official comparison pending cohort decision | `artifacts/handoffs/m2-h02-review-20261117-received-01/receiver/artifacts/m3-h02-v3-comparison-20261117/run_id=m3-h02-v3-comparison-20261117/stage=als_development/attempt_id=01/manifest.json` |
| M3 consumer comparison review | M3 | complete provisional review; consumer acceptance and H04 pending | `artifacts/m3-h02-v3-review-20261117/run_id=m3-h02-v3-review-20261117/stage=m3_comparison_review/attempt_id=02/manifest.json` |
| Bounded raw source profile | M3 | complete bounded profile; representativeness/full-source scan pending | `artifacts/m3-source-profile-20261117/run_id=m3-source-profile-20261117/stage=source_profile/attempt_id=01/profile.json` |
| Serving emulator/read-back | M3/M2 | technical fixture read-back complete; real-data/Firestore acceptance pending | `artifacts/handoffs/m2-m3-received-20261113/receiver-readback-attempt-02.json` |

Every real-data row must add the reviewed commit SHA, run ID, attempt ID,
manifest URI, command and validator output. Fixture success is not real-data
or cloud-scale evidence.
