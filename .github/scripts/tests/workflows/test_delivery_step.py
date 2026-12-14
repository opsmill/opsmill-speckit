"""The step of opsmill-prep that checks the delivery plan that the delivery phase wrote."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml
from support import write

REPO = Path(__file__).resolve().parents[4]
WORKFLOW = REPO / "workflows" / "opsmill-prep" / "workflow.yml"
SCRIPT = REPO / "scripts" / "python" / "delivery.py"
TASKS = "specs/001-x/tasks.md"
ONE = "# Tasks\n\n## Phase 1: Setup\n\n- [ ] T001 one\n- [ ] T002 two\n"
SPLIT = (
    "# Tasks\n\n"
    "## Phase 1: PR A — First\n\n**Branch**: `feat-a`\n**Base**: trunk\n**Changelog**: none — internal\n\n- [ ] T001 one\n\n"
    "## Phase 2: PR B — Second\n\n**Branch**: `feat-b`\n**Base**: PR A\n**Changelog**: required — new option\n\n- [ ] T002 two\n"
)
SINGLE = "DELIVERY: SINGLE | PRS: 1 | STACKS: 1"
STACKED = "DELIVERY: STACKED | PRS: 2 | STACKS: 1"


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    git(root, "config", "user.name", "test")
    git(root, "config", "user.email", "test@example.invalid")
    write(root / ".specify/feature.json", '{"feature_directory": "specs/001-x"}')
    installed = root / ".specify/extensions/opsmill/scripts/python/delivery.py"
    installed.parent.mkdir(parents=True)
    shutil.copy2(SCRIPT, installed)
    write(root / TASKS, ONE)
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "tasks")
    return root


def check(repo: Path, tasks: str, verdict: str) -> subprocess.CompletedProcess:
    """Run the step after a delivery phase that wrote these tasks and printed this verdict."""
    before = git(repo, "rev-parse", "HEAD")
    write(repo / TASKS, tasks)
    git(repo, "commit", "-q", "--allow-empty", "-am", "delivery")
    steps = yaml.safe_load(WORKFLOW.read_text())["steps"]
    step = next(step for step in steps if step["id"] == "check-delivery")
    return subprocess.run(
        ["bash", "-c", step["run"]],
        cwd=repo,
        env={**os.environ, "DELIVERY": f"The plan.\n{verdict}", "BEFORE": before},
        capture_output=True,
        text=True,
        check=False,
    )


def test_goes_on_with_one_pull_request(repo):
    assert check(repo, ONE, SINGLE).returncode == 0


def test_goes_on_with_a_split_that_keeps_every_task(repo):
    assert check(repo, SPLIT, STACKED).returncode == 0


def test_stops_when_the_phase_printed_no_verdict(repo):
    result = check(repo, ONE, "The plan is ready.")

    assert result.returncode == 1
    assert result.stderr.startswith("BLOCKED: the delivery phase printed no DELIVERY line")


def test_stops_when_the_split_lost_a_task(repo):
    result = check(repo, SPLIT.replace("- [ ] T002 two\n", "- [ ] T003 three\n"), STACKED)

    assert result.returncode == 1
    assert "BLOCKED: the delivery plan lost these tasks: T002" in result.stderr


def test_stops_when_a_split_declares_no_branch(repo):
    result = check(repo, ONE, STACKED)

    assert result.returncode == 1
    assert "BLOCKED: tasks.md does not hold a delivery plan" in result.stderr


def test_stops_when_one_pull_request_declares_branches(repo):
    result = check(repo, SPLIT, SINGLE)

    assert result.returncode == 1
    assert result.stderr.startswith("BLOCKED: the delivery phase reported one pull request")
