"""A git repo with a spec directory, on its feature branch, with the fake gh first in PATH."""

import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest
from stack_repo import FAKE_GH, SPEC, TASKS, git
from support import write


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", "-b", "develop", str(root)], check=True)
    git(root, "config", "user.name", "test")
    git(root, "config", "user.email", "test@example.invalid")
    write(root / SPEC / "tasks.md", TASKS)
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "spec")
    git(root, "checkout", "-q", "-b", "ifc-42-split-feature")
    bin_dir = tmp_path / "bin"
    write(bin_dir / "gh", FAKE_GH.replace("PYTHON", sys.executable)).chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("FAKE_GH_STATE", str(tmp_path / "stacks.json"))
    return root


@pytest.fixture
def complete(repo: Path) -> Callable[[str], None]:
    """Tick every task of a phase on the current branch, delete the ledger and commit, as a DONE report does."""

    def tick(letter: str) -> None:
        path = repo / SPEC / "tasks.md"
        text, inside = [], False
        for line in path.read_text().splitlines():
            if line.startswith("## Phase"):
                inside = f"PR {letter} " in line
            text.append(line.replace("- [ ]", "- [X]") if inside else line)
        path.write_text("\n".join(text) + "\n")
        (repo / SPEC / "opsmill-implement-ledger.md").unlink(missing_ok=True)
        write(repo / f"{letter}.txt", f"{letter}\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", f"implement {letter}")

    return tick
