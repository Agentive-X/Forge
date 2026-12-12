# Forge product overview

## Status and source

This working product brief is based on the public product page reviewed on 2026-11-30. It describes intended behavior, not proof of implementation or production readiness. See https://www.agentivex.online/agents/forge.

## MVP implementation status

The MVP accepts a user-selected folder or set of text files and a task description.

- **Analysis** (local, no external calls): file/language inventory, filename-token candidates, test-file names, manifest scripts (never executed), TODO/FIXME locations, and credential-like content findings.
- **Change proposal** (opt-in, `FORGE_MODEL_ENABLED=1`): Claude drafts a summary, unified diff, test plan, and risks. Forge verifies the diff applies exactly to the submitted files and labels the result. Proposals are never applied, committed, or pushed; submissions containing credential-like content are refused before any model call.

Not implemented: repository-provider access, sandboxed test execution, branch/PR creation, multi-tenant workspaces, persistence.

## Users and outcome

Repository-scoped software engineering assistant that fixes bugs, implements tickets, writes tests, reviews code, handles upgrades, and proposes changes through pull requests.

## Primary workflows

- Receive an explicitly scoped repository/task and inspect only granted content.
- Work in an isolated, resource-bounded environment with approved tools.
- Run tests and present a reviewable patch/PR with evidence and limitations.

## MVP workflow

1. Select a repository folder or individual files in the browser and describe the task.
2. Analyze: review inventory, likely files, tests, scripts, markers, and credential warnings.
3. Optionally draft a change proposal and review its diff, test plan, and risks; apply it yourself if you accept it.

## Guardrails and non-goals

- No self-merge, protected-branch writes, or unrestricted repository access.
- No secrets in model context; use short-lived, least-privilege credentials and controlled network access.
- Treat code, issue text, and build output as untrusted; human review and CI are mandatory.
- The MVP executes no commands and writes no files. Code reaches a hosted model only through an opt-in change proposal with no detected credentials.
- Do not upload secrets or confidential source; secret-like filenames are blocked, but file contents are not scanned for credentials.

## Acceptance conditions

- The user can review inputs, evidence, output, and uncertainty before relying on consequential results.
- Every action is authorized for the current workspace and actor; cross-tenant access is denied and tested.
- External effects are disabled by default until the product owner approves a scoped policy and human-review path.
- Failures, incomplete data, and escalation are visible; retries do not duplicate irreversible work.
- Domain evaluation uses reviewed synthetic cases and named acceptance thresholds.

## Open product decisions

- Define execution sandbox, allowed tools/commands, network policy, and credential broker.
- Approve repository provider, user-consent model, and CI/test acceptance requirements.
