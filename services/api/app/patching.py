"""Strict unified-diff application against an in-memory file snapshot.

Used to check that a proposed change applies cleanly to exactly the files the
user submitted. Context and removed lines must match; there is no fuzz.
"""

import re
from dataclasses import dataclass, field

HUNK_HEADER = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
DEV_NULL = "/dev/null"


class PatchError(ValueError):
    """The diff is malformed or does not apply to the snapshot."""


@dataclass
class FilePatch:
    old_path: str | None
    new_path: str | None
    hunks: list[list[str]] = field(default_factory=list)
    hunk_starts: list[int] = field(default_factory=list)


def _strip_prefix(raw: str) -> str | None:
    path = raw.split("\t", 1)[0].strip()
    if path == DEV_NULL:
        return None
    if path.startswith(("a/", "b/")):
        path = path[2:]
    if not path or path.startswith("/") or ".." in path.split("/") or "\\" in path:
        raise PatchError(f"Unsafe or empty path in diff: {raw!r}")
    return path


def parse_unified_diff(diff: str) -> list[FilePatch]:
    lines = diff.splitlines()
    patches: list[FilePatch] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.startswith("--- "):
            i += 1
            continue
        if i + 1 >= len(lines) or not lines[i + 1].startswith("+++ "):
            raise PatchError("A '---' header must be followed by a '+++' header.")
        patch = FilePatch(_strip_prefix(line[4:]), _strip_prefix(lines[i + 1][4:]))
        if patch.old_path is None and patch.new_path is None:
            raise PatchError("A file patch cannot have /dev/null on both sides.")
        i += 2
        while i < len(lines) and lines[i].startswith("@@"):
            match = HUNK_HEADER.match(lines[i])
            if not match:
                raise PatchError(f"Malformed hunk header: {lines[i]!r}")
            old_count = int(match.group(2) or "1")
            new_count = int(match.group(4) or "1")
            patch.hunk_starts.append(int(match.group(1)))
            i += 1
            body: list[str] = []
            seen_old = seen_new = 0
            while i < len(lines) and (seen_old < old_count or seen_new < new_count):
                body_line = lines[i]
                if body_line.startswith("\\"):
                    i += 1
                    continue
                tag = body_line[:1] or " "
                if tag not in " +-":
                    raise PatchError(f"Unexpected line inside hunk: {body_line!r}")
                if tag in " -":
                    seen_old += 1
                if tag in " +":
                    seen_new += 1
                body.append(tag + body_line[1:])
                i += 1
            if seen_old != old_count or seen_new != new_count:
                raise PatchError("Hunk line counts do not match its header.")
            while i < len(lines) and lines[i].startswith("\\"):
                i += 1
            patch.hunks.append(body)
        if not patch.hunks:
            raise PatchError(f"No hunks for {patch.new_path or patch.old_path}.")
        patches.append(patch)
    if not patches:
        raise PatchError("The proposal does not contain a unified diff.")
    return patches


def _apply_hunks(original: list[str], patch: FilePatch) -> list[str]:
    result: list[str] = []
    cursor = 0
    for start, body in zip(patch.hunk_starts, patch.hunks):
        expected = [line[1:] for line in body if line[0] in " -"]
        index = max(start - 1, 0) if expected else start
        if index < cursor or original[index : index + len(expected)] != expected:
            raise PatchError(
                f"Hunk at line {start} of {patch.old_path} does not match the submitted file."
            )
        result.extend(original[cursor:index])
        result.extend(line[1:] for line in body if line[0] in " +")
        cursor = index + len(expected)
    result.extend(original[cursor:])
    return result


def apply_unified_diff(files: dict[str, str], diff: str) -> dict[str, str | None]:
    """Return {path: new content, or None when deleted} for every touched file."""
    changes: dict[str, str | None] = {}
    for patch in parse_unified_diff(diff):
        if patch.old_path is None:
            assert patch.new_path is not None
            if patch.new_path in files:
                raise PatchError(f"{patch.new_path} already exists in the snapshot.")
            original: list[str] = []
        else:
            if patch.old_path not in files:
                raise PatchError(f"{patch.old_path} is not in the submitted files.")
            original = files[patch.old_path].splitlines()
        updated = _apply_hunks(original, patch)
        if patch.new_path is None:
            if updated:
                raise PatchError(f"Deleting {patch.old_path} must remove every line.")
            changes[patch.old_path] = None  # type: ignore[index]
            continue
        if patch.old_path and patch.old_path != patch.new_path:
            changes[patch.old_path] = None
        changes[patch.new_path] = "\n".join(updated) + ("\n" if updated else "")
    return changes
