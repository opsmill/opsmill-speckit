import json
import subprocess
import sys
from pathlib import Path

from support import write

SCRIPT = (
    Path(__file__).resolve().parents[4] / "scripts" / "python" / "workflow_result.py"
)


def run(project: Path, state: dict, log: str | None = None) -> str:
    """What the script prints for a project whose only run has this state and log."""
    write(project / ".specify/workflows/runs/r1/state.json", json.dumps(state))
    if log is not None:
        write(project / ".specify/workflows/runs/r1/log.jsonl", log)
    return subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=project,
        capture_output=True,
        text=True,
        check=True,
    ).stdout


class TestStopReason:
    def test_ends_at_the_end_of_its_line(self, tmp_path):
        state = {
            "status": "failed",
            "step_results": {
                "check-spec": {
                    "output": {
                        "stderr": "BLOCKED: the specify phase wrote no spec.md\n"
                        "Traceback (most recent call last):\n  File x\n"
                    }
                }
            },
        }
        output = run(tmp_path, state)
        assert "BLOCKED: the specify phase wrote no spec.md" in output.splitlines()
        assert "Traceback" not in output

    def test_keeps_a_quote_from_the_input(self, tmp_path):
        stderr = "BLOCKED: x'; touch PWNED; echo '/spec.md is missing\n"
        state = {
            "status": "failed",
            "step_results": {"preflight": {"output": {"stderr": stderr}}},
        }
        assert stderr.strip() in run(tmp_path, state).splitlines()


class TestMissingVerdict:
    def test_quotes_the_end_of_a_phase_output_without_verdict(self, tmp_path):
        state = {
            "status": "failed",
            "step_results": {
                "critique": {
                    "output": {"stdout": "Reading the plan.\nRan out of time."}
                }
            },
        }
        lines = run(tmp_path, state).splitlines()
        assert (
            "critique -> no verdict line; the output of the phase ends: Ran out of time."
            in lines
        )


class TestLog:
    def test_reports_the_lines_it_cannot_read(self, tmp_path):
        started = '{"event": "step_started", "type": "command", "step_id": "plan"}'
        log = f'{started}\n{{"event": "step_sta\n{started}\nnot json\n'
        lines = run(tmp_path, {"status": "failed"}, log).splitlines()
        assert "phases started: plan x2" in lines
        assert (
            "error: .specify/workflows/runs/r1/log.jsonl has 2 lines that are not JSON, "
            "left out of the phase counts: 2, 4"
        ) in lines


class TestNestedVerdicts:
    def test_lists_each_pass_in_the_order_of_the_run(self, tmp_path):
        fallback = "CRITIQUE_VERDICT: PROCEED | CRITIQUE: fallback"
        extension = "CRITIQUE_VERDICT: PROCEED | CRITIQUE: extension"

        def critique(stdout: str) -> dict:
            return {"nodes": [{"result": {"output": {"stdout": stdout}}}]}

        design = {
            "children": [
                {"source": "- id: critique\n", **critique(fallback)},
                critique(extension),
            ]
        }
        prep = {
            "binding": {"definition": "steps:\n- id: design\n"},
            "result": {"output": {"critique": extension}},
            "children": [{"nodes": [design]}],
        }
        state = {
            "status": "failed",
            "step_results": {"prep": {"output": {"critique": extension}}},
            "execution": {"sequence": {"source": "- id: prep\n", "nodes": [prep]}},
        }
        lines = run(tmp_path, state).splitlines()
        assert lines[1:4] == [
            f"prep.design.critique -> {fallback}",
            f"prep.design.critique -> {extension}",
            "coverage: critique full (extension)",
        ]


class TestReviewCoverage:
    REPORT = (
        "STATUS: DONE | SPEC_DIR: /repo/specs/001-x | REVIEW: fallback | REASON: n/a"
    )

    def coverage(self, project: Path) -> str:
        state = {
            "status": "completed",
            "step_results": {"report": {"output": {"stdout": self.REPORT}}},
        }
        write(project / ".specify/workflows/runs/r1/state.json", json.dumps(state))
        output = subprocess.run(
            [sys.executable, str(SCRIPT)],
            cwd=project,
            env={"HOME": str(project / "home"), "PATH": "/usr/bin:/bin"},
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        return next(
            line for line in output.splitlines() if line.startswith("coverage: review")
        )

    def test_says_the_plugin_did_not_run_when_settings_enable_it(self, tmp_path):
        write(
            tmp_path / ".claude/settings.json",
            json.dumps(
                {"enabledPlugins": {"pr-review-toolkit@claude-plugins-official": True}}
            ),
        )
        assert "the review plugin is installed but did not run" in self.coverage(
            tmp_path
        )

    def test_gives_the_install_command_when_no_settings_enable_it(self, tmp_path):
        assert "/plugin install pr-review-toolkit" in self.coverage(tmp_path)

    def test_gives_the_install_command_when_a_local_file_disables_it(self, tmp_path):
        plugin = "pr-review-toolkit@claude-plugins-official"
        write(
            tmp_path / ".claude/settings.json",
            json.dumps({"enabledPlugins": {plugin: True}}),
        )
        write(
            tmp_path / ".claude/settings.local.json",
            json.dumps({"enabledPlugins": {plugin: False}}),
        )
        assert "/plugin install pr-review-toolkit" in self.coverage(tmp_path)

    def test_names_the_agent_instead_of_the_plugin_when_it_is_not_claude(
        self, tmp_path
    ):
        write(
            tmp_path / ".specify/integration.json",
            json.dumps({"integration": "codex", "default_integration": "codex"}),
        )
        line = self.coverage(tmp_path)
        assert "with codex, the review runs in this mode" in line
        assert "/plugin install" not in line
