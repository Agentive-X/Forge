# Forge

![Forge logo](https://www.agentivex.online/agent-logos/forge.png)

**Development Agent by [AgentiveX](https://www.agentivex.online/)**

Forge runs locally. It inventories selected text files, identifies manifests, test files and scripts (without running them), reports TODO/FIXME locations and credential-like content, and, when the operator enables a model, drafts a change as a unified diff that is checked against the submitted files and returned for human review. Forge never applies, commits, or pushes changes. See [docs/HANDOFF.md](docs/HANDOFF.md) for the plan and status.

[Meet Forge](https://www.agentivex.online/agents/forge)

## MVP boundary

- The user selects a folder or individual files in the browser; content is sent only to the loopback FastAPI service.
- Folder selection excludes common generated/dependency directories and secret-like filenames; excluded files are not read or uploaded.
- Analysis makes no external network requests. Change proposals send the selected file text to the configured model provider only when `FORGE_MODEL_ENABLED=1` and no credential-like content is detected.
- Forge does not access a repository path directly, execute commands, edit files, persist uploads, or open pull requests.
- File relevance is a filename-token heuristic, not semantic analysis. Discovered scripts and tests are not run.
- Secret-like filenames are rejected and file contents are checked against known credential formats, but this is not a complete secrets scanner. Do not select credentials, secret values, or confidential material.
- This local MVP is not production-ready and must not be used as evidence of safe code execution or patch quality.

## Repository structure

```text
apps/web/                 React + TypeScript + Vite UI
services/api/             FastAPI read-only analysis API
services/api/tests/       API validation and behavior tests
docs/                     Product, architecture, security, and operations docs
.github/workflows/ci.yml  API tests and web typecheck/build
```

## Local development

Requirements: Node.js 22+ and Python 3.11+.

Create a Python virtual environment and install the pinned API/test dependencies:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r services\api\requirements.txt
```

Start the API in one terminal:

```powershell
.\.venv\Scripts\python.exe -m uvicorn services.api.app.main:app --reload --host 127.0.0.1 --port 8000
```

Install and start the web app in another terminal:

```powershell
npm ci --prefix apps\web
npm run dev --prefix apps\web
```

To enable change proposals, set these before starting the API (a Claude API key or `ant auth login` credentials are required):

```powershell
$env:FORGE_MODEL_ENABLED = "1"
$env:ANTHROPIC_API_KEY = "<your key>"   # or run `ant auth login`
# optional: $env:FORGE_MODEL = "claude-opus-5-5"
```

Open the local Vite URL printed in the terminal. The API listens only on loopback; the Vite development server proxies `/api` requests to it.

## Checks

```powershell
.\.venv\Scripts\python.exe -m pytest services\api\tests
npm ci --prefix apps\web
npm run build --prefix apps\web
```

## Engineering documentation

- [Handoff and plan](docs/HANDOFF.md)
- [Product overview](docs/product/overview.md)
- [Architecture](docs/architecture/overview.md)
- [Security baseline](docs/security/baseline.md)
- [Operations readiness](docs/operations/readiness.md)
- [Contributing](CONTRIBUTING.md)
- [Security reporting](SECURITY.md)

## Support

For help, visit [saadmaz.com/contact](https://saadmaz.com/contact) or email [hello@saadmaz.com](mailto:hello@saadmaz.com).

## License

No license file is included at this time.
