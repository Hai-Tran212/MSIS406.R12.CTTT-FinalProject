# Repository instructions for coding agents

## Start each task

- Read this file, `README.md`, and `docs/agent_workflow.md`. Read the relevant
  config, contract and tests before changing behavior.
- Inspect `git status --short --branch` and the diff. Preserve existing user
  changes. Use the intended task branch; do not switch branches, reset, clean,
  stage unrelated files, commit or push without task authorization.
- Identify the human owner, affected consumers, scope and acceptance criteria.
  Complete authorized implementation and local checks without per-command gates.
  Human review follows the policy in `docs/repository_setup.md`.

## Ownership and authoritative context

| Owner | Area | Read first |
|---|---|---|
| M1 | Runtime, ingestion, Silver, manifests, cloud orchestration | `configs/data_contract.yaml`, `docs/person1/ingestion/runbook.md` |
| M2 | Temporal preparation, ALS/popularity, ranking metrics, raw-ID export | `configs/data_contract.yaml`, ML protocol/config and tests when present |
| M3 | Analytics, serving, BigQuery/Firestore, cost/report assembly | Shared contract, analytics/serving config and tests when present |

- Use the Docker runtime pinned in `configs/toolchain.lock.json` and
  `docker/Dockerfile`. Keep dependency versions and hashes in the
  existing requirements workflow; coordinate shared changes with affected owners.
- Versioned configs/contracts are authoritative. Record accepted decisions in
  `docs/decision_log.md`; do not rely on ignored personal plans or chat history.
- Read the current README, source and tests to distinguish implemented behavior
  from planned modules. Do not claim absent work is done.
- `null` cloud values and `pending_consumer_review` are unresolved, not defaults.

## Work and data boundaries

- Work from small synthetic fixtures first. Bound real-data reads explicitly;
  do not scan/hash the complete source, train at full scale, or operate cloud
  resources unless the task scope authorizes it.
- Preserve raw bytes. Keep datasets, credentials, model files and generated
  outputs outside Git. `.gitignore`/`.dockerignore` are packaging rules, not access controls.
- Publish completed manifests only after validation/read-back. A retry uses a
  new attempt/output. Keep code/config/input identities with results.
- For concurrent editing tasks, use separate branches/worktrees and output
  namespaces. Do not start other agents unless requested by the task/owner.
- Cloud execution, final-test access and release changes follow the recorded
  project policy. Local setup/checks do not imply cloud or full-data acceptance.

## ML invariants

- Filter by train time before aggregating interactions or building mappings.
  Exclude unweighted events first; reject invalid aggregated preferences.
- Freeze windows, weights, candidates, K and evaluation users in the shared ML
  protocol. Keep final-test access separate from development/tuning.
- Compare ALS/popularity with identical labels, candidates and population.
  Left-join predictions; missing lists contribute zero. Report cold entities.
- Keep indexed IDs internal and raw IDs in serving exports. Preserve repeat
  purchases under the declared objective and validate distinct ordered top-K.

## Analytics and serving invariants

- Analytics and ML consume Silver independently. Validate the declared RFM/funnel
  grain, purchase-session frequency and denominators against fixtures.
- Serving consumes one row per raw user with a distinct, ordered recommendation
  array. Validate effective K, same-version popularity fallback and read-back
  before activation; retain the prior version for rollback.

## Verification and handoff

- Documentation only: `pwsh -File scripts/verify.ps1 -Scope repo`.
- Module work: use `-Scope data`, `ml`, `analytics` or `serving`; missing module
  tests are a failure, not a pass. Create meaningful tests with new modules.
- Shared code/config/runtime or PR integration: `pwsh -File scripts/verify.ps1 -Scope all`.
  Add `-Build` after runtime/dependency changes. Windows PowerShell 5.1 can also
  run these scripts; see the workflow guide for the exact commands.
- Do not alter expected results to hide regressions. Test fixture content must
  satisfy the reviewed contract, including embedded LF newlines.
- Report changed behavior, exact checks/results, remaining limitations and
  owner/reviewer. Separate observed evidence from expected or reported results.
  Use the existing PR/handoff templates; keep large logs under ignored `artifacts/`.
