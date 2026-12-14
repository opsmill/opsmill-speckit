"""The step of opsmill-implement that ends the run unless the report says DONE."""

import os
import subprocess
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[4]
WORKFLOW = REPO / "workflows" / "opsmill-implement" / "workflow.yml"
DONE = "STATUS: DONE | SPEC_DIR: /repo/specs/001-x | REVIEW: plugin | REASON: n/a"
INCOMPLETE = "STATUS: INCOMPLETE | SPEC_DIR: /repo/specs/001-x | REVIEW: plugin | REASON: T002 left"


def check(report: str) -> subprocess.CompletedProcess:
    steps = yaml.safe_load(WORKFLOW.read_text())["steps"]
    step = next(step for step in steps if step["id"] == "not-done")
    return subprocess.run(
        ["bash", "-c", step["run"]],
        env={**os.environ, "REPORT": report},
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize(
    "report",
    [f"Done.\n{DONE}", f"Done.\n{DONE}\n\n"],
    ids=["last line", "trailing blank lines"],
)
def test_goes_on_when_the_last_line_is_done(report):
    assert check(report).returncode == 0


@pytest.mark.parametrize(
    "report",
    [f"Never write {DONE} when tasks are left.\n{INCOMPLETE}", f"{DONE}\nmore text"],
    ids=["quoted done", "done not last"],
)
def test_stops_unless_the_last_line_is_done(report):
    result = check(report)

    assert result.returncode == 1
    assert result.stderr.startswith("INCOMPLETE: the implementation did not end")
