# M3 Submission Checklist

**Snapshot:** 2026-11-21
**Status:** Technical evidence and four-method report draft prepared; owner review,
rehearsal and official submission remain pending.

**Owner update — 23 November 2026:** M2-06 accepted the canonical History 07 and
ItemKNN 04 ML replay review. Report-narrative review and remaining team closure
are separate from this technical ACK.

**Narrative update — 24 November 2026:** M2 reviewed/corrected the ML
Methods/Results/Limitations in the current report and M2 manuscript, including
E2. [Review record](report_review_20261124.md) pins this scope; later substantive
changes require rechecking the affected claims.

## Technical evidence

- [x] H03/H04 baseline identities and checksums recorded.
- [x] H04 independent rerun, read-back and comparator passed.
- [x] History + Popularity independent replay/read-back passed.
- [x] ItemKNN independent replay/read-back/seven-table comparison passed.
- [x] Recovery run created when the original History overlay was absent.
- [x] Evidence index, decision log and roadmap updated.
- [x] M2 ML/tolerance/ranking acceptance recorded for History 07/01 and ItemKNN
      04/01: [published M2-06 ACK](evidence/m2_added_methods_acknowledgement_20261123.md).
- [x] M2 supplied the corrected overlay; M3 verified all 38 previously missing
      paths and completed the canonical replay/read-back/comparison.
- [ ] Team changes official acceptance flags after owner reviews.

## Report and presentation

- [x] English report draft updated for all four methods.
- [x] Slide outline updated with four-method metrics and demo fallback.
- [x] Limitations explicitly exclude cloud, full-source, final-test and production claims.
- [ ] M1 reviews data/environment narrative.
- [x] M2 reviews protocol/metrics/ranking narrative in the 24 November ML draft:
      [completed review](report_review_20261124.md).
- [x] E2 measured results, scoped timers, figure and limitations integrated into
      the current ML report draft.
- [ ] Synchronize E2/updated limitations into the final slides and confirm timing.
- [ ] Team freezes report/slides numbers after review.

## Rehearsal and submission

- [x] M3 rehearsal script and five-minute Q&A bank prepared.
- [x] Local demo commands and persisted-receipt fallback identified.
- [ ] Rehearsal 1: 27/11, 15-minute presentation + 5-minute Q&A.
- [ ] Rehearsal 2: 28/11, 15-minute presentation + 5-minute Q&A.
- [ ] All members speak and timing is recorded.
- [ ] Final package checked for secrets, raw data and oversized model files.
- [ ] Official submission channel and deadline confirmed by the team.
- [ ] Submission confirmation saved in the project evidence folder.

## Current blockers

- M2 technical ACK and the scoped 24 November ML narrative review are recorded.
  M1 data/environment review, slide synchronization, final owner/team closure and
  submission work remain open.
- The recovery run is technical evidence only and does not replace the original
  M2 handoff files or hashes.
- Cloud/Firestore/BigQuery/final-test validation is outside the current scope.
