# Forge handoff and plan

Last updated: 2026-12-12

## Source of truth

Public product page: https://www.agentivex.online/agents/forge. Forge is the Development Agent: it fixes bugs, ships features from tickets, writes tests, reviews code, and opens reviewable pull requests that follow the repository's conventions. Guardrails: isolated least-privilege workspaces, never self-merges or pushes to protected branches, human review and CI gate every change.

## Where Forge was

A local, read-only analysis MVP: file inventory, filename-token candidates, test files, scripts (not run), TODO/FIXME markers. No model, no patches.

## Plan

| # | Step | Status |
|---|---|---|
| 1 | Content-level credential detection (`secret_scan.py`): report findings in analysis; block any model call when found. | Done (PR feat/forge-change-proposals) |
| 2 | Opt-in change proposals (`POST /api/v1/change-proposals`): Claude drafts summary, unified diff, test plan, risks via structured output; behind `FORGE_MODEL_ENABLED=1`. | Done (same PR) |
| 3 | Strict diff validation (`patching.py`): the proposal must apply exactly to the submitted files, else it is labeled `invalid_patch`. Path traversal and unknown files are rejected. | Done (same PR) |
| 4 | UI: "Draft change proposal" action, diff/test-plan/risk views, credential warnings. | Done (same PR) |
| 5 | Evaluation set: 20-30 synthetic repos + tasks with expected tests; measure apply rate and test pass rate per model/effort. | Next |
| 6 | Sandboxed verification: run the repository's own test command on the patched snapshot in a throwaway container with no network and no credentials; report results with the proposal. | Next (needs sandbox decision) |
| 7 | GitHub App integration: read a repo at a commit, open a draft PR from a Forge branch. Never merge, never push to protected branches. | Blocked on owner (provider, app permissions, consent model) |
| 8 | Ticket intake (GitHub Issues first, then Jira/Linear). | After step 7 |

## Verification (2026-12-12)

- `python -m pytest services/api/tests`: 24 passed (10 existing + 14 new; the model is faked in tests).
- `npm run build --prefix apps/web` (includes `tsc` typecheck): passed.
- Not verified: a live Claude call (no API key used in this session) and the UI in a browser.

## Known gaps and risks

- Credential detection is pattern-based; it will miss custom or high-entropy secrets without a recognizable format.
- Large snapshots can exceed what one request handles well; the API caps input at 200 files / 5M characters, and an incomplete model response returns HTTP 502.
- Proposals are not compiled or tested (step 6).
- Prompt injection inside repository files is mitigated by prompt framing and by never executing or applying output, not eliminated.

## Open decisions for the owner

1. Model provider and data handling: is sending customer code to the Claude API acceptable for the first pilot, and under which retention terms?
2. Sandbox for running tests (step 6): container runtime, network policy, resource limits.
3. Repository provider and permissions for step 7 (GitHub App with `contents:write` on Forge branches + `pull_requests:write` is the minimum).
