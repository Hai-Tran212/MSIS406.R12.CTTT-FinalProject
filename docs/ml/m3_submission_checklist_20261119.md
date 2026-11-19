# M3 Submission Checklist

**Snapshot:** 2026-11-19
**Status:** Evidence package prepared; team review, rehearsal and official
submission remain pending.

## Technical evidence

- [x] H03 ZIP checksum verified against sidecar.
- [x] H04 independent source SHA and run/attempt recorded.
- [x] Preparation and ALS comparison receipts persisted.
- [x] Owner read-back passed.
- [x] H03/H04 comparator passed with tolerance `1e-6` and no differences.
- [x] M1 data/cohort acceptance recorded.
- [ ] M2 ML/tolerance/ranking acceptance recorded.
- [ ] Team changes the official acceptance flags after both owner reviews.

## Report and presentation

- [x] English report draft contains source, scope, methods, results,
  reproducibility and limitations.
- [x] Slide outline contains a 15-minute run of show and demo fallback.
- [x] No unsupported cloud, full-source, final-test or scalability claims.
- [ ] M1 reviews data/environment narrative.
- [ ] M2 reviews protocol/metrics/ranking narrative.
- [ ] Team freezes report/slides numbers after review.

## Rehearsal and submission

- [x] M3 rehearsal script and five-minute Q&A bank prepared.
- [ ] Rehearsal 1: 27/11, 15-minute presentation + 5-minute Q&A.
- [ ] Rehearsal 2: 28/11, 15-minute presentation + 5-minute Q&A.
- [ ] All members speak and timing is recorded.
- [ ] Final package checked for secrets, raw data and oversized model files.
- [ ] Official submission channel and deadline confirmed by the team.
- [ ] Submission confirmation saved in the project evidence folder.

## Explicit blockers

- M2 acknowledgement is an external review dependency; M3 must not mark it
  accepted without M2's evidence-based response.
- History baseline is not runnable from the current handoff because the M1
  implementation/input mentioned by M1 is not present. It is not substituted
  with a fabricated or fixture-only result.
- Cloud/Firestore/BigQuery/final-test validation is outside the evidence
  available in this local run.
