# Operations readiness

## Current status

The local React/FastAPI MVP has a loopback-only development workflow and automated tests/build checks. There is no deployment target, authentication, persistence, repository-provider integration, or production operations configuration. Change proposals call the Claude API only when `FORGE_MODEL_ENABLED=1`. Production readiness is not established.

## Before any production launch

- Assign service, security, privacy, and domain owners; approve data flows and retention/deletion.
- Document environments, configuration names, secret sources, deployment steps, and access boundaries.
- Define SLOs, health/readiness checks, dashboards, alerts, support escalation, and cost limits.
- Exercise backup restoration, incident response, credential revocation, rollback, and provider outage behavior.
- Validate accessibility and user-visible escalation/approval flows.
- Complete product-specific safety, security, and domain acceptance in a non-production environment.
- Confirm production external actions are disabled until required approvals and guardrails are proven.

## Runbook links

No production runbook exists yet. The MVP has no sandboxed command execution or credentials; do not expose the API beyond loopback. A deployment, provider, or execution runbook is a phase gate before any such capability is added.

## Release status

Do not infer production readiness from a successful build, a marketing page, or a passing local test. Record evidence, reviewers, known limitations, and rollback criteria for each release.
