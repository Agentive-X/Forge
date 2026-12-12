import pytest
from fastapi.testclient import TestClient

from services.api.app.main import app, get_proposal_model
from services.api.app.patching import PatchError, apply_unified_diff
from services.api.app.proposals import DraftProposal, ModelRefusedError
from services.api.app.secret_scan import scan_text

client = TestClient(app)

LOGIN = "def login(user):\n    return user\n"
GOOD_DIFF = """--- a/src/login.py
+++ b/src/login.py
@@ -1,2 +1,4 @@
 def login(user):
+    if user is None:
+        raise ValueError("user is required")
     return user
--- /dev/null
+++ b/tests/test_login.py
@@ -0,0 +1,2 @@
+def test_login_requires_user():
+    pass
"""


class FakeModel:
    name = "fake-model"

    def __init__(self, draft: DraftProposal | None = None, error: Exception | None = None) -> None:
        self.calls = 0
        self._draft = draft
        self._error = error

    def draft(self, task, files):
        self.calls += 1
        if self._error:
            raise self._error
        return self._draft


def draft(diff: str) -> DraftProposal:
    return DraftProposal(summary="Validate user.", diff=diff, test_plan=["pytest"], risks=[])


def request_body(content: str = LOGIN) -> dict:
    return {"task": "Reject a missing user in login", "files": [{"path": "src/login.py", "content": content}]}


@pytest.fixture
def use_model():
    def install(model):
        app.dependency_overrides[get_proposal_model] = lambda: model
        return model

    yield install
    app.dependency_overrides.clear()


# --- secret scanning -------------------------------------------------------


@pytest.mark.parametrize(
    "line,rule",
    [
        ("-----BEGIN RSA PRIVATE KEY-----", "private-key"),
        ("key = 'AKIAABCDEFGHIJKLMNOP'", "aws-access-key"),
        ("token: ghp_" + "a" * 36, "github-token"),
        ('API_KEY = "s3cr3tValue123456"', "assigned-secret"),
    ],
)
def test_scanner_flags_known_credentials(line: str, rule: str) -> None:
    findings = scan_text("config.py", f"x = 1\n{line}\n")
    assert [(f.line, f.rule_id) for f in findings] == [(2, rule)]


def test_scanner_ignores_placeholders() -> None:
    assert scan_text("settings.py", 'API_KEY = "your_api_key_here_123"\npassword = os.environ["X"]\n') == []


def test_analysis_reports_secret_findings() -> None:
    body = request_body('PASSWORD = "hunter2hunter2!"\n')
    report = client.post("/api/v1/repository-analysis", json=body).json()
    assert report["secret_findings"][0]["rule_id"] == "assigned-secret"


# --- patch validation ------------------------------------------------------


def test_patch_applies_modification_and_new_file() -> None:
    changes = apply_unified_diff({"src/login.py": LOGIN}, GOOD_DIFF)
    assert "raise ValueError" in changes["src/login.py"]
    assert changes["tests/test_login.py"].startswith("def test_login_requires_user")


def test_patch_rejects_mismatched_context() -> None:
    with pytest.raises(PatchError, match="does not match"):
        apply_unified_diff({"src/login.py": "def login(u):\n    return u\n"}, GOOD_DIFF)


def test_patch_rejects_unknown_file_and_traversal() -> None:
    with pytest.raises(PatchError, match="not in the submitted files"):
        apply_unified_diff({}, GOOD_DIFF.split("--- /dev/null")[0])
    with pytest.raises(PatchError, match="Unsafe"):
        apply_unified_diff({}, "--- /dev/null\n+++ b/../etc/passwd\n@@ -0,0 +1 @@\n+x\n")


def test_patch_rejects_bad_counts() -> None:
    with pytest.raises(PatchError, match="counts"):
        apply_unified_diff({"a.py": "x\n"}, "--- a/a.py\n+++ b/a.py\n@@ -1,3 +1,1 @@\n x\n")


# --- endpoint --------------------------------------------------------------


def test_proposal_disabled_without_model(use_model) -> None:
    use_model(None)
    response = client.post("/api/v1/change-proposals", json=request_body())
    assert response.status_code == 503


def test_secrets_block_model_call(use_model) -> None:
    model = use_model(FakeModel(draft(GOOD_DIFF)))
    response = client.post("/api/v1/change-proposals", json=request_body(LOGIN + 'TOKEN = "ghp_' + "b" * 36 + '"\n'))
    assert response.status_code == 422
    assert response.json()["detail"]["secret_findings"][0]["rule_id"] == "github-token"
    assert model.calls == 0


def test_valid_proposal_is_ready_for_review(use_model) -> None:
    use_model(FakeModel(draft(GOOD_DIFF)))
    proposal = client.post("/api/v1/change-proposals", json=request_body()).json()
    assert proposal["status"] == "ready_for_review"
    assert proposal["files_changed"] == ["src/login.py", "tests/test_login.py"]
    assert proposal["patch_error"] is None
    assert any("did not apply" in item for item in proposal["limitations"])


def test_non_applying_proposal_is_flagged(use_model) -> None:
    use_model(FakeModel(draft(GOOD_DIFF.replace("def login(user):", "def login(account):"))))
    proposal = client.post("/api/v1/change-proposals", json=request_body()).json()
    assert proposal["status"] == "invalid_patch"
    assert proposal["files_changed"] == []


def test_empty_diff_means_no_change(use_model) -> None:
    use_model(FakeModel(draft("")))
    assert client.post("/api/v1/change-proposals", json=request_body()).json()["status"] == "no_change"


def test_refusal_is_reported(use_model) -> None:
    use_model(FakeModel(error=ModelRefusedError("declined")))
    response = client.post("/api/v1/change-proposals", json=request_body())
    assert response.status_code == 422
    assert response.json()["detail"] == "declined"
