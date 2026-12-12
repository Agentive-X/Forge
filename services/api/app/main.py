import json
import re
import tomllib
from collections import Counter
from datetime import UTC, datetime
from pathlib import PurePosixPath
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .proposals import (
    ChangeProposal,
    ModelRefusedError,
    ModelUnavailableError,
    ProposalModel,
    build_proposal,
    find_secrets,
    model_from_environment,
)
from .secret_scan import SecretFinding, scan_files

MAX_FILES = 200
MAX_FILE_CHARACTERS = 256_000
MAX_REQUEST_CHARACTERS = 5_000_000
MAX_MARKERS = 100

LIMITATIONS = [
    "Forge inspected only the file names and text supplied in this request.",
    "File relevance uses path-name token overlap only; it is not semantic analysis.",
    "Detected project scripts and tests were listed but never executed.",
    "Forge did not generate or apply patches, access a repository, or contact a provider.",
    "Do not submit credentials, secrets, or confidential material.",
]

LANGUAGES = {
    ".c": "C",
    ".cc": "C++",
    ".cpp": "C++",
    ".cs": "C#",
    ".css": "CSS",
    ".go": "Go",
    ".html": "HTML",
    ".java": "Java",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".json": "JSON",
    ".md": "Markdown",
    ".py": "Python",
    ".rs": "Rust",
    ".sh": "Shell",
    ".sql": "SQL",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".toml": "TOML",
    ".vue": "Vue",
    ".xml": "XML",
    ".yaml": "YAML",
    ".yml": "YAML",
}

SECRET_FILE_SUFFIXES = {".key", ".pem", ".p12", ".pfx"}
SECRET_FILE_NAMES = {".env", "id_rsa", "id_ed25519"}
MARKER_PATTERN = re.compile(r"\b(TODO|FIXME)\b", re.IGNORECASE)
TOKEN_PATTERN = re.compile(r"[a-z0-9]+", re.IGNORECASE)


class RepositoryFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str = Field(min_length=1, max_length=240)
    content: str = Field(max_length=MAX_FILE_CHARACTERS)

    @field_validator("path")
    @classmethod
    def validate_path(cls, value: str) -> str:
        if (
            value != value.strip()
            or "\\" in value
            or value.startswith("/")
            or re.match(r"^[A-Za-z]:", value)
            or any(ord(character) < 32 for character in value)
        ):
            raise ValueError("File paths must be clean, relative paths using '/' separators.")

        parts = value.split("/")
        if any(part in {"", ".", ".."} for part in parts):
            raise ValueError("File paths must not contain empty, '.' or '..' segments.")

        filename = parts[-1].casefold()
        suffix = PurePosixPath(filename).suffix
        if (
            filename in SECRET_FILE_NAMES
            or (filename.startswith(".env.") and filename != ".env.example")
            or suffix in SECRET_FILE_SUFFIXES
        ):
            raise ValueError("Secret and environment files must not be submitted.")

        return value

    @field_validator("content")
    @classmethod
    def validate_text_content(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("Only text files can be analyzed.")
        return value


class AnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task: str = Field(min_length=8, max_length=2_000)
    files: list[RepositoryFile] = Field(min_length=1, max_length=MAX_FILES)

    @field_validator("task")
    @classmethod
    def validate_task(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 8:
            raise ValueError("Describe the task in at least 8 non-whitespace characters.")
        return value

    @model_validator(mode="after")
    def validate_request_bounds(self) -> "AnalysisRequest":
        paths = [file.path.casefold() for file in self.files]
        if len(paths) != len(set(paths)):
            raise ValueError("Each submitted file must have a unique path.")

        total_characters = len(self.task) + sum(
            len(file.path) + len(file.content) for file in self.files
        )
        if total_characters > MAX_REQUEST_CHARACTERS:
            raise ValueError(
                f"Combined task and file text must not exceed {MAX_REQUEST_CHARACTERS} characters."
            )
        return self


class FileSummary(BaseModel):
    path: str
    language: str
    characters: int
    lines: int


class FileCandidate(BaseModel):
    path: str
    path_token_overlap: int


class MarkerFinding(BaseModel):
    path: str
    line: int
    marker: str


class ScriptEntry(BaseModel):
    path: str
    name: str
    value: str


class RepositoryAnalysis(BaseModel):
    request_id: str
    generated_at: datetime
    task: str
    file_count: int
    languages: dict[str, int]
    files: list[FileSummary]
    likely_relevant_files: list[FileCandidate]
    project_manifests: list[str]
    test_files: list[str]
    project_scripts: list[ScriptEntry]
    markers: list[MarkerFinding]
    markers_truncated: bool
    secret_findings: list[SecretFinding]
    notes: list[str]
    limitations: list[str]


app = FastAPI(
    title="Forge Local Analysis API",
    version="0.2.0",
    description="Local-only repository inventory, static hints, and reviewable change proposals.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

MANIFEST_NAMES = {
    "Cargo.toml",
    "go.mod",
    "package.json",
    "pom.xml",
    "pyproject.toml",
    "requirements.txt",
}


def _language_for(path: str) -> str:
    suffix = PurePosixPath(path).suffix.casefold()
    return LANGUAGES.get(suffix, "Other")


def _is_test_file(path: str) -> bool:
    name = PurePosixPath(path).name.casefold()
    segments = {segment.casefold() for segment in PurePosixPath(path).parts}
    return (
        "test" in segments
        or "tests" in segments
        or name.startswith("test_")
        or name.endswith(("_test.py", "_test.go", ".test.js", ".test.jsx", ".test.ts", ".test.tsx"))
        or name.endswith((".spec.js", ".spec.jsx", ".spec.ts", ".spec.tsx"))
    )


def _path_overlap(task: str, path: str) -> int:
    task_terms = set(TOKEN_PATTERN.findall(task.casefold()))
    path_terms = set(TOKEN_PATTERN.findall(path.casefold()))
    return len(task_terms & path_terms)


def _inspect_package_scripts(file: RepositoryFile) -> tuple[list[ScriptEntry], str | None]:
    try:
        package = json.loads(file.content)
    except json.JSONDecodeError:
        return [], f"Could not inspect {file.path}: invalid JSON."

    if not isinstance(package, dict):
        return [], f"Could not inspect {file.path}: expected a JSON object."

    scripts = package.get("scripts", {})
    if not isinstance(scripts, dict):
        return [], f"Could not inspect {file.path}: 'scripts' must be an object."

    entries = [
        ScriptEntry(path=file.path, name=name, value=value[:500])
        for name, value in sorted(scripts.items())
        if isinstance(name, str) and isinstance(value, str)
    ]
    return entries, None


def _inspect_pyproject(file: RepositoryFile) -> tuple[list[ScriptEntry], str | None]:
    try:
        project = tomllib.loads(file.content)
    except tomllib.TOMLDecodeError:
        return [], f"Could not inspect {file.path}: invalid TOML."

    project_table = project.get("project", {})
    if not isinstance(project_table, dict):
        return [], f"Could not inspect {file.path}: 'project' must be a table."

    scripts = project_table.get("scripts", {})
    if not isinstance(scripts, dict):
        return [], f"Could not inspect {file.path}: 'project.scripts' must be a table."

    entries = [
        ScriptEntry(path=file.path, name=name, value=value[:500])
        for name, value in sorted(scripts.items())
        if isinstance(name, str) and isinstance(value, str)
    ]
    return entries, None


def analyze_repository(request: AnalysisRequest) -> RepositoryAnalysis:
    files = sorted(request.files, key=lambda file: file.path.casefold())
    summaries = [
        FileSummary(
            path=file.path,
            language=_language_for(file.path),
            characters=len(file.content),
            lines=len(file.content.splitlines()),
        )
        for file in files
    ]
    languages = dict(sorted(Counter(summary.language for summary in summaries).items()))
    candidates = [
        FileCandidate(path=file.path, path_token_overlap=score)
        for file in files
        if (score := _path_overlap(request.task, file.path)) > 0
    ]
    candidates.sort(key=lambda candidate: (-candidate.path_token_overlap, candidate.path.casefold()))

    manifests = sorted(
        file.path
        for file in files
        if PurePosixPath(file.path).name.casefold()
        in {name.casefold() for name in MANIFEST_NAMES}
        or file.path.casefold().endswith(".csproj")
        or PurePosixPath(file.path).name.casefold() in {"build.gradle", "build.gradle.kts", "composer.json"}
    )
    test_files = sorted(file.path for file in files if _is_test_file(file.path))

    scripts: list[ScriptEntry] = []
    notes: list[str] = []
    markers: list[MarkerFinding] = []
    markers_truncated = False

    for file in files:
        filename = PurePosixPath(file.path).name.casefold()
        if filename == "package.json":
            found_scripts, note = _inspect_package_scripts(file)
            scripts.extend(found_scripts)
            if note:
                notes.append(note)
        elif filename == "pyproject.toml":
            found_scripts, note = _inspect_pyproject(file)
            scripts.extend(found_scripts)
            if note:
                notes.append(note)

        for line_number, line in enumerate(file.content.splitlines(), start=1):
            match = MARKER_PATTERN.search(line)
            if not match:
                continue
            if len(markers) >= MAX_MARKERS:
                markers_truncated = True
                break
            markers.append(
                MarkerFinding(
                    path=file.path,
                    line=line_number,
                    marker=match.group(1).upper(),
                )
            )

    return RepositoryAnalysis(
        request_id=str(uuid4()),
        generated_at=datetime.now(UTC),
        task=request.task,
        file_count=len(files),
        languages=languages,
        files=summaries,
        likely_relevant_files=candidates[:10],
        project_manifests=manifests,
        test_files=test_files,
        project_scripts=scripts,
        markers=markers,
        markers_truncated=markers_truncated,
        secret_findings=scan_files([(file.path, file.content) for file in files]),
        notes=notes,
        limitations=LIMITATIONS,
    )


@app.get("/healthz")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/v1/repository-analysis", response_model=RepositoryAnalysis)
def create_repository_analysis(request: AnalysisRequest) -> RepositoryAnalysis:
    return analyze_repository(request)


def get_proposal_model() -> ProposalModel | None:
    return model_from_environment()


@app.post("/api/v1/change-proposals", response_model=ChangeProposal)
def create_change_proposal(
    request: AnalysisRequest,
    model: ProposalModel | None = Depends(get_proposal_model),
) -> ChangeProposal:
    files = [(file.path, file.content) for file in request.files]
    findings = find_secrets(files)
    if findings:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Credential-like content was found; nothing was sent to the model. Remove it and retry.",
                "secret_findings": [finding.model_dump() for finding in findings],
            },
        )
    if model is None:
        raise HTTPException(
            status_code=503,
            detail="Change proposals are disabled. Set FORGE_MODEL_ENABLED=1 and model credentials to enable them.",
        )
    try:
        return build_proposal(request.task, files, model)
    except ModelRefusedError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ModelUnavailableError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
