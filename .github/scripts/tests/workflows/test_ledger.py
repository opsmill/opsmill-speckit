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


def run_step(repo: Path, step_id: str, **env: str) -> str:
    steps = yaml.safe_load(WORKFLOW.read_text())["steps"]
    step = next(step for step in steps if step["id"] == step_id)
    return subprocess.run(
        ["bash", "-c", step["run"]],
        cwd=repo,
        env={**os.environ, "SPEC_DIR": "specs/001-x", **env},
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def test_a_base_commit_rebased_away_is_replaced_in_the_ledger(tmp_path):
    repo = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    git(repo, "config", "user.name", "test")
    git(repo, "config", "user.email", "test@example.invalid")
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

    head = git(repo, "rev-parse", "HEAD")
    base = run_step(repo, "base")
    run_step(repo, "ledger", BASE=base)

    assert base == head
    assert (repo / LEDGER).read_text() == (
        f"# Implementation ledger\n\nBase commit: {base}\n\n## Chunk 1\n"
    )
    assert git(repo, "status", "--porcelain") == ""
    assert (
        git(repo, "log", "-1", "--format=%s")
        == "implement: record the base commit in the ledger"
    )
