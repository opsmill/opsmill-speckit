"""A spec directory split into pull request phases, and a fake `gh stack` that records its stacks in a file."""

import json
import os
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "python" / "pr_stack.py"
SPEC = "specs/ifc-42-split-feature"

FAKE_GH = """#!PYTHON
import json, os, subprocess, sys

state_path = os.environ["FAKE_GH_STATE"]
args = sys.argv[1:]
if os.environ.get("FAKE_GH_MISSING") or args[:1] != ["stack"]:
    print("unknown command", file=sys.stderr)
    sys.exit(1)
args = args[1:]
stacks = json.load(open(state_path)) if os.path.exists(state_path) else []
git = lambda *a: subprocess.run(["git", *a], check=True, capture_output=True, text=True).stdout.strip()
current = git("branch", "--show-current")
mine = next((s for s in stacks if current in s["branches"]), None)
if args[:1] == ["--help"]:
    sys.exit(0)
if args[:2] == ["view", "--json"]:
    if mine is None:
        sys.exit(1)
    print(json.dumps({"trunk": mine["trunk"], "currentBranch": current,
                      "branches": [{"name": b} for b in mine["branches"]]}))
elif args[:2] == ["init", "--base"]:
    trunk, branch = args[2], args[3]
    git("checkout", "-q", "-b", branch, trunk)
    stacks.append({"trunk": trunk, "branches": [branch]})
elif args[:1] == ["add"]:
    if mine is None or mine["branches"][-1] != current:
        print("can only add branches to the top of the stack", file=sys.stderr)
        sys.exit(1)
    git("checkout", "-q", "-b", args[1])
    mine["branches"].append(args[1])
else:
    sys.exit(2)
json.dump(stacks, open(state_path, "w"))
"""

TASKS = """# Tasks: Split feature

## Phase 1: PR A — Storage layer

**Base:** `develop`
**Estimate:** 300 changed lines
**Jira:** IFC-43

Add the storage.

- [ ] T001 Write the storage tests
- [ ] T002 Add the storage

## Phase 2: PR B — Callers

**Base:** A

Use the storage.

- [ ] T003 [P] Call the storage
- [ ] T004 Add a towncrier fragment `changelog/+callers.added.md`

## Phase 3: PR C — Unrelated fix

**Base:** `develop`

- [ ] T005 Fix the label
"""


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def run(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], cwd=repo, capture_output=True, text=True
    )


def stacks(repo: Path) -> list:
    path = Path(os.environ["FAKE_GH_STATE"])
    return json.loads(path.read_text()) if path.exists() else []
