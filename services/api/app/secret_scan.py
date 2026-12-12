"""Content-level credential detection for submitted files.

Forge must never forward credentials to a model provider. These rules flag
well-known credential formats; they reduce risk but are not a complete
secrets scanner, so the UI still tells users not to submit secrets.
"""

import re
from dataclasses import dataclass

from pydantic import BaseModel


@dataclass(frozen=True)
class SecretRule:
    rule_id: str
    description: str
    pattern: re.Pattern[str]


SECRET_RULES: tuple[SecretRule, ...] = (
    SecretRule("private-key", "PEM private key block", re.compile(r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----")),
    SecretRule("aws-access-key", "AWS access key ID", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    SecretRule("github-token", "GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{40,})\b")),
    SecretRule("anthropic-key", "Anthropic API key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}")),
    SecretRule("openai-key", "OpenAI-style API key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9]{32,}\b")),
    SecretRule("slack-token", "Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    SecretRule("stripe-key", "Stripe secret key", re.compile(r"\b(?:sk|rk)_live_[A-Za-z0-9]{16,}\b")),
    SecretRule("google-api-key", "Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    SecretRule(
        "assigned-secret",
        "Credential-like value assigned to a secret-named variable",
        re.compile(
            r"""(?ix)\b[\w.-]*(?:password|passwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token)[\w.-]*
            \s*[:=]\s*["']([^"'\s$<>{}]{12,})["']"""
        ),
    ),
)

PLACEHOLDER_HINTS = ("example", "changeme", "placeholder", "your_", "your-", "xxxx", "dummy", "redacted")


class SecretFinding(BaseModel):
    path: str
    line: int
    rule_id: str
    description: str


def _is_placeholder(match: re.Match[str]) -> bool:
    value = (match.group(1) if match.groups() else match.group(0)).casefold()
    return any(hint in value for hint in PLACEHOLDER_HINTS)


def scan_text(path: str, content: str) -> list[SecretFinding]:
    findings: list[SecretFinding] = []
    for line_number, line in enumerate(content.splitlines(), start=1):
        for rule in SECRET_RULES:
            match = rule.pattern.search(line)
            if match and not _is_placeholder(match):
                findings.append(
                    SecretFinding(path=path, line=line_number, rule_id=rule.rule_id, description=rule.description)
                )
    return findings


def scan_files(files: list[tuple[str, str]]) -> list[SecretFinding]:
    findings: list[SecretFinding] = []
    for path, content in files:
        findings.extend(scan_text(path, content))
    return findings
