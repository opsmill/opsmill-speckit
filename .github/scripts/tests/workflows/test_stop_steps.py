"""The steps of opsmill-prep and opsmill-implement that stop a run on a missing verdict or unticked tasks."""

import os
import subprocess
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[4]
WORKFLOWS = REPO / "workflows"


def find_step(steps: list, step_id: str) -> dict | None:
    for step in steps:
        if step.get("id") == step_id:
            return step
        for key in ("steps", "then", "else"):
            found = find_step(step.get(key) or [], step_id)
            if found:
                return found
    return None


def run(
    workflow: str, step_id: str, cwd: Path | None = None, before: str = "", **env: str
) -> subprocess.CompletedProcess:
    steps = yaml.safe_load((WORKFLOWS / workflow / "workflow.yml").read_text())["steps"]
    step = find_step(steps, step_id)
    assert step is not None, step_id
    source = step["run"].replace("{{ steps.before_tasks.output.stdout }}", before)
    return subprocess.run(
        ["bash", "-c", source],
        cwd=cwd,
        env={**os.environ, **env},
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("verdict", ["PROCEED", "RETHINK"])
def test_critique_check_goes_on_with_a_verdict(verdict):
    output = f"Findings.\nCRITIQUE_VERDICT: {verdict} | CRITIQUE: extension"
    assert run("opsmill-prep", "check-critique", CRITIQUE=output).returncode == 0


@pytest.mark.parametrize(
    "output", ["", "The critique ran out of time."], ids=["empty", "no verdict"]
)
def test_critique_check_stops_without_a_verdict(output):
    result = run("opsmill-prep", "check-critique", CRITIQUE=output)

    assert result.returncode == 1
    assert result.stderr.startswith(
        "BLOCKED: the critique phase printed no CRITIQUE_VERDICT line"
    )


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def feature_repo(tmp_path: Path, write_report: bool) -> tuple[Path, str]:
    """A repo whose feature directory gets an alignment report, or not, after the tasks commit."""
    repo = tmp_path / "repo"
    feature = repo / "specs" / "001-x"
    feature.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    git(repo, "config", "user.name", "test")
    git(repo, "config", "user.email", "test@example.invalid")
    (repo / ".specify").mkdir()
    (repo / ".specify" / "feature.json").write_text(
        '{"feature_directory": "specs/001-x"}'
    )
    (feature / "tasks.md").write_text("- [ ] T001 Do it\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "tasks")
    before = git(repo, "rev-parse", "HEAD")
    if write_report:
        (feature / "alignment-check.md").write_text("# Alignment check\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "alignment")
    return repo, before


@pytest.mark.parametrize(
    "verdict", ["ALIGNED", "MINOR_DRIFT", "SIGNIFICANT_DRIFT", "UNREACHABLE", "SKIPPED"]
)
def test_alignment_check_goes_on_with_a_verdict_and_a_report(tmp_path, verdict):
    repo, before = feature_repo(tmp_path, write_report=True)
    output = f"Checked.\nALIGNMENT: {verdict}"
    result = run("opsmill-prep", "check-align", repo, before, ALIGNMENT=output)

    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "output", ["", "Could not fetch the PRD."], ids=["empty", "no verdict"]
)
def test_alignment_check_stops_without_a_verdict(tmp_path, output):
    repo, before = feature_repo(tmp_path, write_report=True)
    result = run("opsmill-prep", "check-align", repo, before, ALIGNMENT=output)

    assert result.returncode == 1
    assert result.stderr.startswith(
        "BLOCKED: the alignment phase printed no ALIGNMENT line"
    )


def test_alignment_check_stops_when_no_report_was_written(tmp_path):
    repo, before = feature_repo(tmp_path, write_report=False)
    result = run(
        "opsmill-prep", "check-align", repo, before, ALIGNMENT="ALIGNMENT: ALIGNED"
    )

    assert result.returncode == 1
    assert result.stderr.startswith(
        "BLOCKED: the alignment phase wrote no alignment-check.md in this run"
    )


def test_tasks_check_goes_on_when_every_task_is_ticked(tmp_path):
    (tmp_path / "tasks.md").write_text(
        "## Phase 1\n- [x] T001 Do it\n  - [X] T002 Nested\n"
    )
    assert (
        run("opsmill-implement", "tasks-left", SPEC_DIR=str(tmp_path)).returncode == 0
    )


def test_tasks_check_stops_on_an_unticked_task(tmp_path):
    (tmp_path / "tasks.md").write_text(
        "## Phase 1\n- [x] T001 Do it\n  - [ ] T002 Left\n"
    )
    result = run("opsmill-implement", "tasks-left", SPEC_DIR=str(tmp_path))

    assert result.returncode == 1
    assert result.stderr.startswith("INCOMPLETE: tasks.md has unticked tasks")


def test_alignment_check_stops_when_the_commit_before_cannot_be_read(tmp_path):
    repo, _ = feature_repo(tmp_path, write_report=True)
    result = run(
        "opsmill-prep", "check-align", repo, "", ALIGNMENT="ALIGNMENT: ALIGNED"
    )

    assert result.returncode == 1
    assert result.stderr.startswith("BLOCKED: the alignment phase wrote no")
