"""The steps of opsmill-implement that choose the base commit and record it in the ledger."""

import os
import subprocess
from pathlib import Path

import yaml
from support import write

REPO = Path(__file__).resolve().parents[4]
WORKFLOW = REPO / "workflows" / "opsmill-implement" / "workflow.yml"
LEDGER = "specs/001-x/opsmill-implement-ledger.md"


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def find(steps: list, step_id: str) -> dict | None:
    for step in steps or []:
        if step.get("id") == step_id:
            return step
        for key in ("steps", "then", "else"):
            found = find(step.get(key), step_id)
            if found:
                return found
    return None


def run_step(repo: Path, step_id: str, **env: str) -> str:
    step = find(yaml.safe_load(WORKFLOW.read_text())["steps"], step_id)
    assert step is not None, step_id
    return subprocess.run(
        ["bash", "-c", step["run"]],
        cwd=repo,
        env={**os.environ, "SPEC_DIR": "specs/001-x", "PHASE": "all", **env},
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def test_a_base_commit_rebased_away_is_replaced_in_the_ledger(tmp_path):
    repo = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    git(repo, "config", "user.name", "test")
    git(repo, "config", "user.email", "test@example.invalid")
    scripts = repo / ".specify" / "extensions" / "opsmill" / "scripts"
    scripts.mkdir(parents=True)
    (scripts / "python").symlink_to(REPO / "scripts" / "python")
    write(repo / "specs" / "001-x" / "tasks.md", "## Phase 1: Setup\n\n- [ ] T001 x\n")
    git(repo, "commit", "-q", "--allow-empty", "-m", "start")
    git(repo, "checkout", "-q", "-b", "old")
    git(repo, "commit", "-q", "--allow-empty", "-m", "rebased away")
    stale = git(repo, "rev-parse", "HEAD")
    git(repo, "checkout", "-q", "-")
    git(repo, "commit", "-q", "--allow-empty", "-m", "after the rebase")
    write(
        repo / LEDGER,
        f"# Implementation ledger\n\nBase commit: {stale}\n\n## Chunk 1\n",
    )

    letter = run_step(repo, "phase")
    base = run_step(repo, "base")

    assert letter == "-"
    assert base == git(repo, "rev-parse", "HEAD")
    assert (repo / LEDGER).read_text() == (
        f"# Implementation ledger\n\nBase commit: {base}\n\n## Chunk 1\n"
    )
    assert run_step(repo, "left", LETTER=letter) == "1"
