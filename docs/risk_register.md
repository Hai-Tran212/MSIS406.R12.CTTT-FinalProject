# M3 Risk Register

| ID | Risk | Impact | Mitigation | Owner | Status |
|---|---|---|---|---|---|
| M3-R01 | Silver contract lacks M1 acceptance | Analytics integration cannot be declared real | Keep fixture validator green; request review before T06 | M3/M1 | open |
| M3-R02 | BigQuery route is selected but not cloud-validated | Cloud analytics load is unavailable | Run connector/load smoke and obtain M1 review before real integration | M3/M1 | open |
| M3-R03 | No real Silver manifest | Findings cannot be claimed as real-data results | Continue fixture work; attach exact accepted manifest at integration | M1/M3 | open |
| M3-R04 | Serving input is unavailable | Firestore integration cannot start | Freeze serving schema and validate against M2 fixture when supplied | M2/M3 | open |

Risks are closed only with command output, an accepted manifest or a recorded
team decision. Do not close a risk because code exists locally.
