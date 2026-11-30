import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from services.api.app.main import AnalysisRequest, app

client = TestClient(app)


def valid_request() -> dict:
    return {
        "task": "Review the login route",
        "files": [
            {
                "path": "src/auth/login.py",
                "content": "def login():\n    # TODO: add rate limiting\n    return None\n",
            },
            {
                "path": "tests/test_login.py",
                "content": "def test_login():\n    assert True\n",
            },
            {
                "path": "package.json",
                "content": '{"scripts":{"test":"vitest run","build":"vite build"}}',
            },
        ],
    }


def test_analysis_returns_inventory_and_read_only_hints() -> None:
    response = client.post("/api/v1/repository-analysis", json=valid_request())

    assert response.status_code == 200
    report = response.json()
    assert report["file_count"] == 3
    assert report["languages"] == {"JSON": 1, "Python": 2}
    assert report["likely_relevant_files"][0]["path"] == "src/auth/login.py"
    assert report["test_files"] == ["tests/test_login.py"]
    assert report["project_scripts"][0]["name"] == "build"
    assert report["project_scripts"][1]["value"] == "vitest run"
    assert report["markers"] == [{"path": "src/auth/login.py", "line": 2, "marker": "TODO"}]
    assert "return None" not in response.text
    assert any("never executed" in item for item in report["limitations"])


def test_analysis_rejects_path_traversal_and_absolute_paths() -> None:
    for path in ("../outside.py", "src/../../outside.py", "/root/secrets.py", "C:/repo/file.py"):
        payload = valid_request()
        payload["files"][0]["path"] = path

        response = client.post("/api/v1/repository-analysis", json=payload)

        assert response.status_code == 422, path


def test_analysis_rejects_secret_files_and_binary_text() -> None:
    for path in (".env", "config/.env.production", "keys/private.pem", "id_rsa"):
        payload = valid_request()
        payload["files"][0]["path"] = path

        response = client.post("/api/v1/repository-analysis", json=payload)

        assert response.status_code == 422, path

    payload = valid_request()
    payload["files"][0]["content"] = "text\x00binary"
    assert client.post("/api/v1/repository-analysis", json=payload).status_code == 422


def test_env_example_is_not_treated_as_a_secret_file() -> None:
    payload = valid_request()
    payload["files"][0] = {
        "path": ".env.example",
        "content": "API_KEY=replace-me",
    }

    response = client.post("/api/v1/repository-analysis", json=payload)

    assert response.status_code == 200
    assert ".env.example" in [file["path"] for file in response.json()["files"]]


def test_analysis_rejects_duplicate_paths_case_insensitively() -> None:
    payload = valid_request()
    payload["files"].append({"path": "SRC/auth/login.py", "content": "different"})

    response = client.post("/api/v1/repository-analysis", json=payload)

    assert response.status_code == 422


def test_analysis_enforces_file_and_request_limits() -> None:
    payload = valid_request()
    payload["files"] = [
        {"path": f"src/file_{index}.txt", "content": "text"}
        for index in range(201)
    ]
    assert client.post("/api/v1/repository-analysis", json=payload).status_code == 422

    payload = valid_request()
    payload["files"][0]["content"] = "x" * 256_001
    assert client.post("/api/v1/repository-analysis", json=payload).status_code == 422

    with pytest.raises(ValidationError):
        AnalysisRequest.model_validate(
            {
                "task": "Review this repository",
                "files": [
                    {"path": f"src/file_{index}.txt", "content": "x" * 256_000}
                    for index in range(20)
                ],
            }
        )


def test_package_script_inspection_reports_invalid_manifest_without_failing() -> None:
    payload = valid_request()
    payload["files"][2]["content"] = "{not valid json"

    response = client.post("/api/v1/repository-analysis", json=payload)

    assert response.status_code == 200
    assert response.json()["project_scripts"] == []
    assert response.json()["notes"] == ["Could not inspect package.json: invalid JSON."]


def test_pyproject_inspection_handles_malformed_shape_and_lists_scripts() -> None:
    payload = valid_request()
    payload["files"] = [
        {"path": "pyproject.toml", "content": 'project = "not-a-table"'}
    ]

    malformed = client.post("/api/v1/repository-analysis", json=payload)

    assert malformed.status_code == 200
    assert malformed.json()["notes"] == ["Could not inspect pyproject.toml: 'project' must be a table."]

    payload["files"][0]["content"] = '[project.scripts]\ncheck = "python -m pytest"'
    valid = client.post("/api/v1/repository-analysis", json=payload)

    assert valid.status_code == 200
    assert valid.json()["project_scripts"] == [
        {"path": "pyproject.toml", "name": "check", "value": "python -m pytest"}
    ]
