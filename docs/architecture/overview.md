# Forge architecture

## Status

Target architecture brief, not an implementation or compliance assertion. Keep this document synchronized with the actual deployment and approved product scope.

## Current repository evidence

The local MVP has a React/TypeScript browser UI under `apps/web` and a FastAPI service under `services/api`.

- `POST /api/v1/repository-analysis` returns file/language counts, test-file matches, manifest scripts, TODO/FIXME locations, filename-token candidates, and credential-like findings (`secret_scan.py`). No external calls.
- `POST /api/v1/change-proposals` scans for credentials first and refuses (HTTP 422) if any are found. Otherwise, when `FORGE_MODEL_ENABLED=1`, it asks Claude (`proposals.py`, default `claude-opus-5-5`, structured output) for a summary, unified diff, test plan, and risks, then strictly applies the diff in memory to the submitted files (`patching.py`) and labels it `ready_for_review`, `no_change`, or `invalid_patch`. Nothing is written to disk.

The API listens on loopback in the documented local command and the UI proxies through Vite. This is a local development boundary, not a production security architecture.

## Target service boundary

This product owns its domain workflow, API/UI, data model, evaluations, and product-specific integrations. Shared identity, authorization, model access, approvals, audit, and handoff capabilities are proposed platform contracts; no runtime dependency is assumed until it is implemented, versioned, and reviewed.

## Request flow

1. The user explicitly selects files through the browser; no filesystem path is opened by the service.
2. Validate relative paths, reject secret-like filenames and binary text, and enforce file/request bounds.
3. Inspect names and text in memory using deterministic metadata and marker rules; never execute discovered scripts.
4. Return a bounded report containing metadata, not submitted source contents.
5. Discard request data after the response; no file changes or external effects occur.

## Product-specific data and controls

Submitted source text and task descriptions are processed by the local API for the request/response lifecycle. The MVP does not write uploads to disk, log file contents, or contact a model/provider. It rejects absolute/traversal paths, duplicate paths, secret-like filenames, NUL-containing files, excessive file counts, and oversized text. Filename overlap is a heuristic and not semantic analysis.

## Dependencies and failure behavior

Use explicit timeouts, bounded retries, idempotency for external actions, and visible escalation for unrecoverable failures. Model/provider outages must not silently produce success-shaped responses. Define degraded behavior and rollback before enabling a live integration.

## Not yet specified

Hosted topology, repository-provider access, model-provider and code-retention policy, a command-execution sandbox, authorization, data retention, SLOs, and operational owners remain open until approved. No command execution or patch generation is in the current MVP.
