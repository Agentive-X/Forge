# Forge

![Forge logo](https://www.agentivex.online/agent-logos/forge.png)

**Development Agent by [AgentiveX](https://www.agentivex.online/)**

Forge's first MVP is a local, read-only repository snapshot. It inventories selected text files, identifies common project manifests and test-file names, lists scripts without running them, and reports TODO/FIXME locations. It does not generate patches or use an AI provider.

[Meet Forge](https://www.agentivex.online/agents/forge)

## MVP boundary

- The user selects a folder or individual files in the browser; content is sent only to the loopback FastAPI service.
- Folder selection excludes common generated/dependency directories and secret-like filenames; excluded files are not read or uploaded.
- Forge does not access a repository path directly, execute commands, edit files, generate code, persist uploads, or make external network requests.
- File relevance is a filename-token heuristic, not semantic analysis. Discovered scripts and tests are not run.
- Secret-like filenames are rejected, but this is not a secrets scanner. Do not select credentials, secret values, or confidential material.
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

Open the local Vite URL printed in the terminal. The API listens only on loopback; the Vite development server proxies `/api` requests to it.

## Checks

```powershell
.\.venv\Scripts\python.exe -m pytest services\api\tests
npm ci --prefix apps\web
npm run build --prefix apps\web
```

## Engineering documentation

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
