"""The workflow inputs reach shell steps only through their environment."""

from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[4]
WORKFLOWS = sorted((REPO / "workflows").glob("*/workflow.yml"))


def shell_runs(steps: list) -> list[tuple[str, str]]:
    found = []
    for step in steps or []:
        if step.get("type") == "shell":
            found.append((step["id"], step["run"]))
        for key in ("steps", "then", "else"):
            found.extend(shell_runs(step.get(key)))
    return found


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda path: path.parent.name)
def test_no_input_is_rendered_into_shell_source(workflow):
    steps = yaml.safe_load(workflow.read_text())["steps"]
    rendered = [step_id for step_id, run in shell_runs(steps) if "inputs." in run]
    assert rendered == []
