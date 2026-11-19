# M3 Analytics and Recommendation Evaluation Report (Draft)

**Status:** Technical draft based on the verified H03 v5 handoff and M3 H04
independent rerun. Official team acceptance is still pending.

## 1. Executive summary

M3 reviewed the H03 v5 recommendation comparison and reproduced it from a
fresh source archive and the received data overlay. ALS and weighted popularity
were evaluated on the same frozen population, candidate catalog, labels, K=10,
and metric denominators. The H04 comparison passed with no detected difference
in preparation semantics, persisted metrics, or ordered ranked item lists.

ALS achieved higher MAP@10 and catalog coverage on this development cohort.
Weighted popularity had slightly higher Recall@10. These results are a
verified local technical baseline, not a claim of production quality,
cloud-scale performance, final-test performance, or official acceptance.

## 2. Data and evaluation scope

The selected development window is 2019-10-01 through 2019-11-15 under the H02
v5 cohort policy. The Silver input contains 60,925 events after 58 duplicate
events were removed and zero events were quarantined. The evaluation-only
comparison uses 78 frozen evaluation users, 100 eligible purchase pairs, 11,188
candidate items and 872,664 scoring pairs. Training contains 2,697 users,
21,331 weighted interactions, 38,140 train events and 22,785 development
holdout events.

The evaluation population is intentionally bounded. It is suitable for a
reproducible development comparison and limitation analysis; it is not a
representativeness or final-test claim.

## 3. Method

The comparison uses the shared evaluation protocol and the same candidate and
label population for both models. K is requested and effective at 10. Missing
prediction users remain in the frozen denominator; both models produced all 78
prediction users in this run. Cold and excluded entities are retained in the
preparation/read-back counts rather than silently dropped.

H04 was executed from source SHA
`9ed413c5f6fa2120b9a5f8fa0b9d6d2b790a746e` in Docker with Python 3.11.14,
Spark 3.5.3, `local[2]`, 1g driver memory and four shuffle partitions.

## 4. Results

| Model | MAP@10 | Recall@10 | Coverage@10 | Missing prediction users |
|---|---:|---:|---:|---:|
| ALS | 0.1124440374 | 0.2446581197 | 0.0151948516 | 0 |
| Weighted popularity | 0.1006308506 | 0.2478632479 | 0.0008938148 | 0 |

The ALS-minus-popularity deltas are +0.0118131868 MAP@10, -0.0032051282
Recall@10 and +0.0143010368 Coverage@10. On this cohort, ALS therefore has
the stronger ranking score and broader catalog coverage, while popularity has
a small Recall@10 advantage.

## 5. Reproducibility and verification

The H03 ZIP checksum matched its supplied sidecar. Immutable handoff
verification passed for 239 source files and 483 payload files. M3 then ran a
fresh preparation, ALS refit, owner read-back and comparison in a separate
receiver namespace. The comparator used an absolute metric tolerance of
`1e-6`; the differences list was empty. Preparation semantics and ranked item
lists matched. Model and Parquet byte equality were not required by the
protocol.

Primary receipts:

- H03 declaration: `artifacts/handoffs/handoff-2026118/h03_v5_baseline_20261119.md`
- H04 commands: `artifacts/m3-h03-v5-rerun-20261119-02/commands.json`
- H04 owner read-back: `artifacts/m3-h03-v5-rerun-20261119-02/owner-readback.json`
- H04 comparison: `artifacts/m3-h03-v5-rerun-20261119-02/rerun-comparison.json`
- M3 acknowledgement: `docs/ml/evidence/h04_m3_acknowledgement_20261119.md`

## 6. Limitations and acceptance boundary

This is a local development comparison. It does not validate BigQuery,
Firestore, cloud orchestration, production serving, full-source scalability or
final-test access. The evaluation population is bounded and must not be
presented as a general population estimate. `official_comparison` and
`consumer_acceptance` remain pending until M1/M2/the team records acceptance.

## 7. Conclusion

The H03 v5 comparison is reproducible and technically consistent under the
declared protocol. The evidence supports using the verified metrics and
limitations in the report and presentation draft. The remaining gate is human
acceptance of the handoff, after which the draft can be frozen for submission.
