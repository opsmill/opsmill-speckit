import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from support import write

REPO = Path(__file__).resolve().parents[4]
SCRIPT = REPO / "scripts" / "python" / "workflow_view.py"
WORKFLOWS = ("opsmill-prep", "opsmill-implement", "opsmill-auto")
SPEC_DIR = "specs/001-feature"


def started(step: str, at: str) -> str:
    return json.dumps({"event": "step_started", "step_id": step, "type": "command",
                       "timestamp": f"2026-12-14T10:{at}+00:00"})


def completed(step: str, at: str) -> str:
    return json.dumps({"event": "step_completed", "step_id": step, "status": "completed",
                       "timestamp": f"2026-12-14T10:{at}+00:00"})


def add_run(project: Path, run_id: str, state: dict, log: list[str]) -> None:
    state = {"run_id": run_id, "created_at": f"2026-12-14T10:00:0{run_id[-1]}", **state}
    write(project / f".specify/workflows/runs/{run_id}/state.json", json.dumps(state))
    write(project / f".specify/workflows/runs/{run_id}/log.jsonl", "\n".join(log) + "\n")


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """A project with the three workflows installed and a feature whose tasks are half done."""
    for workflow in WORKFLOWS:
        target = tmp_path / ".specify/workflows" / workflow / "workflow.yml"
        target.parent.mkdir(parents=True)
        shutil.copy(REPO / "workflows" / workflow / "workflow.yml", target)
    write(tmp_path / SPEC_DIR / "spec.md", "# Spec\n")
    write(tmp_path / SPEC_DIR / "tasks.md", "- [x] T001 a\n- [x] T002 b\n- [ ] T003 c\n- [ ] T004 d\n")
    write(tmp_path / ".specify/feature.json", json.dumps({"feature_directory": SPEC_DIR}))
    return tmp_path


def view(project: Path, *args: str) -> dict:
    """The data of the page that the script writes, and the lines it prints."""
    result = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=project,
                            capture_output=True, text=True, check=True)
    page = project / re.search(r"^page: (.+)$", result.stdout, re.MULTILINE).group(1)
    data = re.search(r'<script id="data" type="application/json">(.*?)</script>',
                     page.read_text(), re.DOTALL).group(1)
    return json.loads(data.replace("<\\/", "</"))


def nodes(data: dict) -> dict:
    return {node["id"]: node for node in data["nodes"]}


def edges(data: dict, kind: str) -> dict:
    return {(edge["source"], edge["target"]): edge for edge in data["edges"] if edge["kind"] == kind}


def prep_done(project: Path) -> None:
    add_run(project, "p1", {"workflow_id": "opsmill-prep", "status": "completed",
                            "step_results": {"spec_dir": {"output": {"stdout": SPEC_DIR}}}},
            [started("specify", "00:00"), completed("specify", "02:00"),
             started("design:plan", "02:00"), completed("design:plan", "04:00"),
             started("design:critique", "04:00"), completed("design:critique", "05:00"),
             started("design:replan:1", "05:00"), completed("design:replan:1", "06:00"),
             started("design:critique:1", "06:00"), completed("design:critique:1", "07:00"),
             started("tasks", "07:00"), completed("tasks", "08:00"),
             started("align", "08:00"), completed("align", "09:00")])


class TestGraph:
    def test_draws_every_phase_loop_and_stop_of_the_workflows(self, project):
        prep_done(project)
        data = view(project)
        found = nodes(data)
        for phase in ("specify", "realign", "plan", "replan", "plan-after-realign", "critique",
                      "tasks", "align"):
            assert f"opsmill-prep/{phase}" in found
        for phase in ("chunk", "review", "report"):
            assert f"opsmill-implement/{phase}" in found
        loops = edges(data, "loop")
        assert loops[("opsmill-prep/critique", "opsmill-prep/replan")]["label"] == "RETHINK"
        assert loops[("opsmill-prep/align", "opsmill-prep/realign")]["label"] == "DRIFT"
        assert loops[("opsmill-implement/chunk", "opsmill-implement/chunk")]["loop"]["max"] == 20
        exits = edges(data, "exit")
        assert {exits[(f"opsmill-prep/{source}", "opsmill-prep/exit-blocked")]["label"]
                for source in ("critique", "align")} <= {"RETHINK", "DRIFT", "PRD unreadable"}
        assert ("opsmill-implement/report", "opsmill-implement/exit-incomplete") in exits
        assert ("opsmill-prep/align", "opsmill-implement/chunk") in edges(data, "main")

    def test_shows_only_short_labels(self, project):
        prep_done(project)
        data = view(project)
        shown = [node["label"] for node in data["nodes"]] + [edge["label"] for edge in data["edges"]]
        assert all(len(text.split()) <= 3 for text in shown)


class TestState:
    def test_marks_the_phase_that_runs_and_counts_the_passes(self, project):
        prep_done(project)
        add_run(project, "i2", {"workflow_id": "opsmill-implement", "status": "running",
                                "inputs": {"spec_dir": SPEC_DIR}},
                [started("chunks:chunk", "10:00"), completed("chunks:chunk", "15:00"),
                 started("chunks:chunk:1", "15:00"), completed("chunks:chunk:1", "20:00"),
                 started("chunks:chunk:2", "20:00")])
        data = view(project)
        found = nodes(data)
        assert data["live"] is True
        assert found["opsmill-implement/chunk"]["state"] == "running"
        assert found["opsmill-implement/chunk"]["passes"] == 3
        assert found["opsmill-implement/chunk"]["progress"] == {"done": 2, "total": 4}
        assert found["opsmill-implement/review"]["state"] == "todo"
        assert found["opsmill-prep/replan"]["state"] == "done"
        assert found["opsmill-prep/critique"]["passes"] == 2
        loop = edges(data, "loop")[("opsmill-prep/critique", "opsmill-prep/replan")]["loop"]
        assert loop == {"count": 2, "max": 3}
        assert [frame["run"] for frame in data["frames"]] == ["p1", "i2"]

    def test_marks_the_stop_that_ended_the_run(self, project):
        add_run(project, "p1", {"workflow_id": "opsmill-prep", "status": "failed",
                                "current_step_id": "stop-on-design"},
                [started("specify", "00:00"), completed("specify", "01:00")])
        data = view(project)
        assert nodes(data)["opsmill-prep/exit-blocked"]["state"] == "failed"

    def test_keeps_the_url_of_a_page_drawn_before_the_feature_was_known(self, project):
        add_run(project, "p1", {"workflow_id": "opsmill-prep", "status": "running"},
                [started("specify", "00:00")])
        first = subprocess.run([sys.executable, str(SCRIPT)], cwd=project,
                               capture_output=True, text=True, check=True).stdout
        assert "run-p1.html" in first
        write(project / ".specify/workflows/runs/opsmill-view/run-p1.url", "https://claude.ai/artifact/x\n")
        state = project / ".specify/workflows/runs/p1/state.json"
        state.write_text(json.dumps({**json.loads(state.read_text()),
                                     "step_results": {"spec_dir": {"output": {"stdout": SPEC_DIR}}}}))
        second = subprocess.run([sys.executable, str(SCRIPT)], cwd=project,
                                capture_output=True, text=True, check=True).stdout
        assert "001-feature.html" in second
        assert "url: https://claude.ai/artifact/x" in second


class TestNoRun:
    def test_fails_with_a_message(self, tmp_path):
        result = subprocess.run([sys.executable, str(SCRIPT)], cwd=tmp_path,
                                capture_output=True, text=True)
        assert result.returncode != 0
        assert "no workflow run found" in result.stderr
