# Forge product overview

## Status and source

This working product brief is based on the public product page reviewed on 2026-11-30. It describes intended behavior, not proof of implementation or production readiness. See https://www.agentivex.online/agents/forge.

## Users and outcome

Repository-scoped software engineering assistant that fixes bugs, implements tickets, writes tests, reviews code, handles upgrades, and proposes changes through pull requests.

## Primary workflows

- Receive an explicitly scoped repository/task and inspect only granted content.
- Work in an isolated, resource-bounded environment with approved tools.
- Run tests and present a reviewable patch/PR with evidence and limitations.

## Guardrails and non-goals

- No self-merge, protected-branch writes, or unrestricted repository access.
- No secrets in model context; use short-lived, least-privilege credentials and controlled network access.
- Treat code, issue text, and build output as untrusted; human review and CI are mandatory.

## Acceptance conditions

- The user can review inputs, evidence, output, and uncertainty before relying on consequential results.
- Every action is authorized for the current workspace and actor; cross-tenant access is denied and tested.
- External effects are disabled by default until the product owner approves a scoped policy and human-review path.
- Failures, incomplete data, and escalation are visible; retries do not duplicate irreversible work.
- Domain evaluation uses reviewed synthetic cases and named acceptance thresholds.

## Open product decisions

- Define execution sandbox, allowed tools/commands, network policy, and credential broker.
- Approve repository provider, user-consent model, and CI/test acceptance requirements.
