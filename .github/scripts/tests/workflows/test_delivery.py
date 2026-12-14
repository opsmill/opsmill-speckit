"""The script that reads the delivery plan of tasks.md and prepares the branch of each pull request."""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from support import write

SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "python" / "delivery.py"
SPEC = "specs/001-x"
TASKS = f"{SPEC}/tasks.md"
# A gh that tracks stacks in .git/fake-stack, as far as the script uses gh stack.
FAKE_GH = """#!/bin/sh
[ "$1" = stack ] || exit 64
shift
state="$(git rev-parse --git-dir)/fake-stack"
case "$1" in
  init) git checkout -q -b "$4" && echo "$4 $3" >> "$state" ;;
  add)
    trunk=$(awk -v b="$(git branch --show-current)" '$1 == b { print $2 }' "$state")
    git checkout -q -b "$2" && echo "$2 $trunk" >> "$state" ;;
  view)
    trunk=$(awk -v b="$(git branch --show-current)" '$1 == b { print $2 }' "$state" 2>/dev/null)
    [ -n "$trunk" ] || { echo "not part of a stack" >&2; exit 2; }
    printf '{"trunk": "%s"}' "$trunk" ;;
  *) exit 64 ;;
esac
"""


def phase(number: int, label: str, base: str, tasks: str, branch: str | None = None) -> str:
    return (
        f"## Phase {number}: PR {label} — Part {label}\n\n"
        f"**Branch**: `{branch or 'feat-' + label.lower()}`\n"
        f"**Base**: {base}\n"
        f"**Changelog**: none — internal\n\n{tasks}\n"
    )


STACKED = (
    "# Tasks\n\n"
    + phase(1, "A", "trunk", "- [ ] T001 one\n- [ ] T002 two\n")
    + phase(2, "B", "PR A", "- [ ] T003 three\n")
    + phase(3, "C", "trunk", "- [ ] T004 four\n")
    + "## Notes\n\n- [ ] not a task of a phase\n"
)
SINGLE = "# Tasks\n\n## Phase 1: Setup\n\n- [X] T001 one\n- [ ] T002 two\n\n## Phase 2: Story\n\n- [ ] T003 three\n"


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", "-b", "feature", str(root)], check=True)
    git(root, "config", "user.name", "test")
    git(root, "config", "user.email", "test@example.invalid")
    gh = write(tmp_path / "bin" / "gh", FAKE_GH)
    gh.chmod(0o755)
    return root


def commit(repo: Path, text: str, message: str = "tasks") -> None:
    write(repo / TASKS, text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)


def run(repo: Path, *args: str, **env: str) -> subprocess.CompletedProcess:
    path = f"{repo.parent / 'bin'}{os.pathsep}{os.environ['PATH']}"
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=repo,
        env={**os.environ, "PATH": path, **env},
        capture_output=True,
        text=True,
    )


def out(repo: Path, *args: str, **env: str) -> str:
    result = run(repo, *args, **env)
    assert result.returncode == 0, result.stderr
    return result.stdout


def tick(repo: Path, task: str) -> None:
    path = repo / TASKS
    path.write_text(path.read_text().replace(f"- [ ] {task}", f"- [X] {task}"))
    git(repo, "commit", "-q", "-am", f"tick {task}")


class TestOnePullRequest:
    """A tasks.md that declares no branch is delivered on the current branch."""

    def test_start_changes_nothing(self, repo):
        commit(repo, SINGLE)

        assert out(repo, "start", SPEC) == ""
        assert git(repo, "branch", "--show-current") == "feature"

    def test_counts_the_whole_file_as_one_phase(self, repo):
        commit(repo, SINGLE)

        assert out(repo, "left", SPEC) == "2"
        assert out(repo, "left", SPEC, "--phase") == "2"

    def test_keeps_the_base_commit_of_the_run(self, repo):
        commit(repo, SINGLE)

        assert out(repo, "base", SPEC, BASE="abc1234") == "abc1234"
        assert out(repo, "scope", SPEC) == ""


class TestStacks:
    def test_creates_the_branch_of_the_first_pull_request_on_the_current_branch(self, repo):
        commit(repo, STACKED)

        assert out(repo, "start", SPEC) == "Phase 1: PR A — Part A"
        assert git(repo, "branch", "--show-current") == "feat-a"
        assert out(repo, "base", SPEC) == git(repo, "rev-parse", "feature")

    def test_stays_on_a_pull_request_that_has_open_tasks(self, repo):
        commit(repo, STACKED)
        out(repo, "start", SPEC)
        tick(repo, "T001")

        assert out(repo, "start", SPEC) == "Phase 1: PR A — Part A"
        assert out(repo, "left", SPEC, "--phase") == "1"
        assert out(repo, "left", SPEC) == "2"

    def test_stacks_the_next_pull_request_on_a_finished_one(self, repo):
        commit(repo, STACKED)
        out(repo, "start", SPEC)
        tick(repo, "T001")
        tick(repo, "T002")
        below = git(repo, "rev-parse", "HEAD")

        assert out(repo, "start", SPEC) == "Phase 2: PR B — Part B"
        assert git(repo, "branch", "--show-current") == "feat-b"
        assert out(repo, "base", SPEC) == below
        assert out(repo, "left", SPEC, "--phase") == "1"

    def test_a_finished_stack_leaves_the_other_stack_for_another_run(self, repo):
        commit(repo, STACKED)
        out(repo, "start", SPEC)
        tick(repo, "T001")
        tick(repo, "T002")
        out(repo, "start", SPEC)
        tick(repo, "T003")

        assert out(repo, "left", SPEC) == "0"
        assert out(repo, "scope", SPEC) == (
            "SCOPE: phases=1,2 | REPORT: opsmill-implement-report.md | STACKS_LEFT: 1"
        )

    def test_starts_the_second_stack_from_the_trunk_of_the_first(self, repo):
        commit(repo, STACKED)
        out(repo, "start", SPEC)
        tick(repo, "T001")
        tick(repo, "T002")
        out(repo, "start", SPEC)
        tick(repo, "T003")

        assert out(repo, "start", SPEC) == "Phase 3: PR C — Part C"
        assert git(repo, "branch", "--show-current") == "feat-c"
        assert git(repo, "rev-parse", "HEAD") == git(repo, "rev-parse", "feature")
        assert out(repo, "left", SPEC) == "1"
        assert out(repo, "scope", SPEC) == (
            "SCOPE: phases=3 | REPORT: opsmill-implement-report-pr-c.md | STACKS_LEFT: 0"
        )

    def test_prints_nothing_once_every_pull_request_is_done(self, repo):
        commit(repo, STACKED.replace("- [ ] T", "- [X] T"))

        assert out(repo, "start", SPEC) == ""
        assert git(repo, "branch", "--show-current") == "feature"

    def test_lists_each_stack_with_its_branches(self, repo):
        commit(repo, STACKED)
        out(repo, "start", SPEC)

        assert out(repo, "status", SPEC).splitlines() == [
            "stack 1: 2 pull requests",
            "  Phase 1: PR A — Part A | feat-a (created) | base: trunk | changelog: none | 2 open tasks",
            "  Phase 2: PR B — Part B | feat-b (not created) | base: PR A | changelog: none | 1 open tasks",
            "stack 2: 1 pull requests",
            "  Phase 3: PR C — Part C | feat-c (not created) | base: trunk | changelog: none | 1 open tasks",
        ]

    def test_stops_when_gh_stack_fails(self, repo):
        commit(repo, STACKED)
        (repo.parent / "bin" / "gh").write_text("#!/bin/sh\necho 'unknown command \"stack\"' >&2\nexit 1\n")

        result = run(repo, "start", SPEC)

        assert result.returncode == 1
        assert result.stderr.startswith("BLOCKED: gh stack init --base feature feat-a failed")
        assert "gh extension install github/gh-stack" in result.stderr


class TestCheck:
    def test_accepts_a_plan_that_keeps_every_task(self, repo):
        commit(repo, SINGLE)
        before = git(repo, "rev-parse", "HEAD")
        commit(repo, STACKED, "delivery")

        assert out(repo, "check", TASKS, "--before", before) == "ok: 3 pull requests in 2 stacks\n"

    def test_refuses_a_plan_that_lost_a_task(self, repo):
        commit(repo, SINGLE.replace("T003 three", "T003 three\n- [ ] T009 nine"))
        before = git(repo, "rev-parse", "HEAD")
        commit(repo, STACKED, "delivery")

        result = run(repo, "check", TASKS, "--before", before)

        assert result.returncode == 1
        assert result.stderr == "BLOCKED: the delivery plan lost these tasks: T009\n"

    def test_refuses_a_tasks_file_that_does_not_split_the_feature(self, repo):
        commit(repo, SINGLE)

        assert run(repo, "check", TASKS).returncode == 1

    @pytest.mark.parametrize(
        ("text", "reason"),
        [
            (STACKED.replace("**Base**: PR A\n", ""), "Phase 2: PR B — Part B: lacks a **Base** line"),
            (STACKED.replace("**Base**: PR A", "**Base**: PR Z"), "its base PR Z is not a phase above it"),
            (STACKED.replace("feat-b", "feat-a"), "feat-a is the branch of several phases"),
            (STACKED.replace("feat-c", "feat..c"), "`feat..c` is not a valid branch name"),
            (
                STACKED.replace("**Base**: trunk\n**Changelog**: none — internal\n\n- [ ] T004", "**Base**: PR A\n**Changelog**: none — internal\n\n- [ ] T004"),
                "PR A is the base of several pull requests",
            ),
            (STACKED.replace("- [ ] T003 three\n", ""), "Phase 2: PR B — Part B: lacks a task"),
            (STACKED.replace("PR C — Part C", "Part C"), "lacks a `PR <letter> — <title>` heading"),
        ],
        ids=["no base", "unknown base", "branch used twice", "bad branch", "two on one base", "no task", "no label"],
    )
    def test_refuses_a_plan_that_gh_stack_cannot_hold(self, repo, text, reason):
        commit(repo, text)

        result = run(repo, "check", TASKS)

        assert result.returncode == 1
        assert reason in result.stderr
