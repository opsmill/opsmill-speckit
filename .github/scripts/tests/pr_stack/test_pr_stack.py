"""pr_stack.py puts each pull request phase of tasks.md on its own stacked branch."""

from stack_repo import SPEC, git, run, stacks
from support import write

LEDGER = f"{SPEC}/opsmill-implement-ledger.md"


class TestCheck:
    def test_goes_on_with_pull_request_phases(self, repo):
        result = run(repo, "check", SPEC, "all")

        assert result.returncode == 0, result.stderr

    def test_goes_on_without_pull_request_phases(self, repo):
        write(repo / SPEC / "tasks.md", "## Phase 1: Setup\n\n- [ ] T001 Do it\n")

        assert run(repo, "check", SPEC, "all").returncode == 0

    def test_stops_when_gh_stack_is_missing(self, repo, monkeypatch):
        monkeypatch.setenv("FAKE_GH_MISSING", "1")

        result = run(repo, "check", SPEC, "all")

        assert result.returncode == 1
        assert result.stderr.startswith(
            "BLOCKED: tasks.md delivers pull request phases"
        )
        assert "gh extension install github/gh-stack" in result.stderr

    def test_stops_on_a_phase_that_does_not_exist(self, repo):
        result = run(repo, "check", SPEC, "D")

        assert result.stderr == "BLOCKED: tasks.md has no phase for PR D\n"

    def test_stops_on_a_phase_that_opens_no_pull_request(self, repo):
        text = (repo / SPEC / "tasks.md").read_text()
        write(repo / SPEC / "tasks.md", text + "\n## Phase 4: Polish\n\n- [ ] T006 x\n")

        result = run(repo, "check", SPEC, "all")

        assert result.stderr.startswith(
            "BLOCKED: tasks.md mixes pull request phases with other phases: ## Phase 4: Polish"
        )

    def test_stops_on_a_base_that_comes_later(self, repo):
        text = (
            (repo / SPEC / "tasks.md").read_text().replace("**Base:** A", "**Base:** C")
        )
        write(repo / SPEC / "tasks.md", text)

        result = run(repo, "check", SPEC, "all")

        assert result.stderr.startswith(
            "BLOCKED: PR B stacks on PR C, which is not an earlier phase"
        )


class TestStart:
    def test_starts_the_first_pull_request_on_the_feature_branch(self, repo):
        feature = git(repo, "rev-parse", "HEAD")

        result = run(repo, "start", SPEC, "all")

        assert result.stdout == "A"
        assert git(repo, "branch", "--show-current") == "ifc-42-a-storage-layer"
        assert stacks(repo) == [
            {"trunk": "ifc-42-split-feature", "branches": ["ifc-42-a-storage-layer"]}
        ]
        assert (repo / LEDGER).read_text() == (
            f"# Implementation ledger\n\nBase commit: {feature}\nPhase: A\n"
        )

    def test_adds_the_next_pull_request_on_top_of_its_base(self, repo, complete):
        run(repo, "start", SPEC, "all")
        complete("A")
        top_of_a = git(repo, "rev-parse", "HEAD")

        result = run(repo, "start", SPEC, "all")

        assert result.stdout == "B"
        assert git(repo, "branch", "--show-current") == "ifc-42-b-callers"
        assert stacks(repo)[0]["branches"] == [
            "ifc-42-a-storage-layer",
            "ifc-42-b-callers",
        ]
        assert f"Base commit: {top_of_a}\nPhase: B\n" in (repo / LEDGER).read_text()

    def test_starts_an_isolated_pull_request_from_the_feature_branch(
        self, repo, complete
    ):
        feature = git(repo, "rev-parse", "HEAD")
        for letter in "AB":
            run(repo, "start", SPEC, "all")
            complete(letter)

        result = run(repo, "start", SPEC, "all")

        assert result.stdout == "C"
        assert stacks(repo)[1] == {
            "trunk": "ifc-42-split-feature",
            "branches": ["ifc-42-c-unrelated-fix"],
        }
        assert git(repo, "merge-base", "HEAD", "ifc-42-split-feature") == feature
        assert f"Base commit: {feature}\n" in (repo / LEDGER).read_text()

    def test_stops_when_the_base_pull_request_is_not_implemented(self, repo):
        result = run(repo, "start", SPEC, "B")

        assert result.returncode == 1
        assert result.stderr.startswith(
            "BLOCKED: PR B stacks on PR A: implement PR A first, on ifc-42-a-storage-layer"
        )

    def test_picks_up_the_branch_and_the_ledger_of_an_unfinished_phase(self, repo):
        run(repo, "start", SPEC, "A")
        ledger = (repo / LEDGER).read_text()
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "first chunk")
        git(repo, "checkout", "-q", "ifc-42-split-feature")

        result = run(repo, "start", SPEC, "A")

        assert result.stdout == "A"
        assert git(repo, "branch", "--show-current") == "ifc-42-a-storage-layer"
        assert (repo / LEDGER).read_text() == ledger
        assert len(stacks(repo)) == 1

    def test_implements_a_tasks_md_without_pull_request_phases_on_the_current_branch(
        self, repo
    ):
        write(repo / SPEC / "tasks.md", "## Phase 1: Setup\n\n- [ ] T001 Do it\n")

        result = run(repo, "start", SPEC, "all")

        assert result.stdout == "-"
        assert git(repo, "branch", "--show-current") == "ifc-42-split-feature"
        assert stacks(repo) == []

    def test_replaces_a_base_commit_rebased_away_in_the_ledger(self, repo):
        write(repo / SPEC / "tasks.md", "## Phase 1: Setup\n\n- [ ] T001 Do it\n")
        git(repo, "checkout", "-q", "-b", "old")
        git(repo, "commit", "-q", "--allow-empty", "-m", "rebased away")
        stale = git(repo, "rev-parse", "HEAD")
        git(repo, "checkout", "-q", "-")
        git(repo, "commit", "-q", "--allow-empty", "-m", "after the rebase")
        write(
            repo / LEDGER,
            f"# Implementation ledger\n\nBase commit: {stale}\n\n## Chunk 1\n",
        )

        run(repo, "start", SPEC, "all")

        head = git(repo, "rev-parse", "HEAD")
        assert (repo / LEDGER).read_text() == (
            f"# Implementation ledger\n\nBase commit: {head}\n\n## Chunk 1\n"
        )


class TestCounts:
    def test_left_counts_the_open_tasks_of_one_phase(self, repo):
        assert run(repo, "left", SPEC, "B").stdout == "2"

    def test_left_counts_every_open_task_without_a_phase(self, repo):
        assert run(repo, "left", SPEC, "-").stdout == "5"

    def test_open_reads_each_phase_on_its_branch(self, repo, complete):
        run(repo, "start", SPEC, "all")
        complete("A")
        git(repo, "checkout", "-q", "ifc-42-split-feature")

        assert run(repo, "open", SPEC, "A").stdout == "0"
        assert run(repo, "open", SPEC, "all").stdout == "3"

    def test_next_skips_the_implemented_phases(self, repo, complete):
        run(repo, "start", SPEC, "all")
        complete("A")

        assert run(repo, "next", SPEC, "all").stdout == "B"
        assert run(repo, "next", SPEC, "A").stdout == ""


def test_table_lists_the_pull_requests_in_stack_order(repo, complete):
    run(repo, "start", SPEC, "all")
    complete("A")

    rows = run(repo, "table", SPEC).stdout.splitlines()[2:]

    assert rows == [
        "| A | Storage layer | `ifc-42-a-storage-layer` | `ifc-42-split-feature` | 5 "
        "| 300 changed lines | no | implemented |",
        "| B | Callers | `ifc-42-b-callers` | PR A | - | - | yes | next |",
        "| C | Unrelated fix | `ifc-42-c-unrelated-fix` | `ifc-42-split-feature` | - "
        "| - | no | to do |",
    ]
