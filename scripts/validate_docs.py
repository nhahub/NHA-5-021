#!/usr/bin/env python3
"""Offline scaffold checks, not scientific validation or a Markdown renderer."""

import argparse
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit

OWNERS = {
    "fares-ahmed": "docs/research/fares-ahmed/FaresAhmed.md",
    "fares-hesham": "docs/research/fares-hesham/Fareshesham.md",
    "hassan-gebril": "docs/research/hassan-gebril/Hassan.md",
    "shahd-usama": "docs/research/shahd-usama/Shahd.md",
    "zeina-emad": "docs/research/zeina-emad/Zeina.md",
}
REQUIRED = (
    "README.md", "docs/github.md", "docs/roadmap.md", "docs/pipeline.md",
    "docs/templates/source-investigation.md",
    "docs/references/Nasa Features.md",
    "docs/references/NASA Visual Intelligence Platform Proposal.pdf",
    ".github/PULL_REQUEST_TEMPLATE.md", ".github/CODEOWNERS.example",
    ".github/ISSUE_TEMPLATE/work-item.yml", ".github/workflows/docs-ci.yml",
    "scripts/setup_branches.sh", "scripts/setup_branches.py", ".gitignore",
    ".gitattributes", *OWNERS.values(),
    "requirements/requirements-data.txt", "requirements/requirements-imagery.txt",
    "scripts/profiling/profile_koi.py", "scripts/profiling/profile_toi.py",
)
SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "tmp", "output", "__pycache__"}
# Inline Markdown links used by this scaffold, with optional angle-bracket paths.
LINK = re.compile(r"\[[^\]\n]*\]\(\s*(<[^>]+>|[^\s)]+)(?:\s+\"[^\"]*\")?\s*\)")


def prose(text):
    """Exclude fenced example code so placeholders are not treated as paths."""
    fence = None
    for line in text.splitlines():
        marker = re.match(r"^\s*(`{3,}|~{3,})", line)
        if marker:
            token = marker.group(1)
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence):
                fence = None
            continue
        if fence is None:
            yield line


def validate_links(path, root):
    errors = []
    for line in prose(path.read_text(encoding="utf-8-sig")):
        for match in LINK.finditer(line):
            href = match.group(1).strip("<>")
            parsed = urlsplit(href)
            if parsed.scheme or parsed.netloc or not parsed.path:
                continue
            target = (path.parent / unquote(parsed.path)).resolve()
            if not target.is_relative_to(root):
                errors.append(f"{path.relative_to(root)}: link leaves repository: {href}")
            elif not target.exists():
                errors.append(f"{path.relative_to(root)}: missing link target: {href}")
    return errors


def validate(root):
    root = root.resolve()
    errors = [f"Missing or empty required file: {name}" for name in REQUIRED
              if not (root / name).is_file() or (root / name).stat().st_size == 0]
    for branch, filename in OWNERS.items():
        path = root / filename
        if path.is_file() and f"`{branch}`" not in path.read_text(encoding="utf-8-sig"):
            errors.append(f"{filename}: missing canonical owner branch {branch}")
        if not (root / "docs/research" / branch).is_dir():
            errors.append(f"Missing research directory: docs/research/{branch}")
    for path in root.rglob("*.md"):
        if not SKIP_DIRS.intersection(path.relative_to(root).parts):
            errors.extend(validate_links(path, root))
    for filename in ("anti-gravity.md", "agent-launch-prompts.md", "docs/agent-launch-prompts.md"):
        path = root / filename
        if path.is_file() and re.search(r"branch[^\n]*(?:`Hassan`|\bis Hassan(?=[\s;,.]|$)|\bHassan branch\b)",
                                        path.read_text(encoding="utf-8-sig"), re.IGNORECASE):
            errors.append(f"{filename}: stale Hassan branch; use hassan-gebril")
    codeowners = root / ".github/CODEOWNERS"
    if codeowners.is_file() and "ADMIN_GITHUB_HANDLE" in codeowners.read_text(encoding="utf-8-sig"):
        errors.append("Active CODEOWNERS contains an unresolved administrator placeholder")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    errors = validate(args.root)
    if errors:
        print("Documentation structure FAILED:")
        for error in errors:
            print(f"- {error}")
        return 1
    print("PASS: required scaffold, owner branches and local inline-link targets.")
    print("Not checked: external URLs, heading anchors, scientific correctness, data access,")
    print("model performance, GitHub permissions or deployment.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
