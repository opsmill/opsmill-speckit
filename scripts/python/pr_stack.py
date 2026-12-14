#!/usr/bin/env python3
"""Deliver the tasks of a spec directory as a stack of pull requests.

Usage:
    pr_stack.py check SPEC_DIR PHASE   stop with a BLOCKED line when the run cannot start
    pr_stack.py start SPEC_DIR PHASE   put the work on the branch of the next phase, print its letter
    pr_stack.py next SPEC_DIR PHASE    print the letter of the next phase that has open tasks
    pr_stack.py left SPEC_DIR LETTER   print the number of open tasks of a phase in the working tree
    pr_stack.py open SPEC_DIR PHASE    print the number of open tasks in scope, each phase read on its branch
    pr_stack.py table SPEC_DIR         print one Markdown row per pull request
    pr_stack.py page SPEC_DIR [OUT]    write the tracking page and print its path

A pull request phase of tasks.md has the heading `## Phase <N>: PR <letter> — <title>`
and a `**Base:**` line: the letter of the pull request it stacks on, or the trunk.
PHASE is one letter, or `all`. The letter `-` stands for a tasks.md without
pull request phases, which the run implements on the current branch.
"""

import html
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

HEADING = re.compile(r"^##\s+Phase\s+(\d+)\s*:\s*(.*?)\s*$")
PR_TITLE = re.compile(r"^PR\s+([A-Z])\s*[—–:-]+\s*(.+)$")
FIELD = re.compile(r"^\*\*(Base|Estimate|Jira|Branch)\s*:?\*\*\s*:?\s*(.*?)\s*$")
TASK = re.compile(r"^\s*- \[([ xX])\]\s+(T\d+)\b(.*)$")
OPEN_LINE = re.compile(r"^\s*- \[ \]")
BASE_LETTER = re.compile(r"^(?:PR\s+)?([A-Z])\.?$")
CHANGELOG = re.compile(r"changelog|towncrier", re.IGNORECASE)
PREFIX = re.compile(r"(?:[a-z]+-)*\d+")
LEDGER = "opsmill-implement-ledger.md"
VIEW_DIR = Path(".specify/workflows/runs/opsmill-view")
TEMPLATE = Path(__file__).with_name("stack_page.html")
INSTALL = (
    "install the gh stack extension: gh extension install github/gh-stack "
    "(see https://gh.io/stacks)"
)


class Blocked(Exception):
    """The run cannot go on; the message follows `BLOCKED: `."""


@dataclass
class Phase:
    number: int
    letter: str
    title: str
    base: str = ""
    trunk: str = ""
    estimate: str = ""
    jira: str = ""
    branch: str = ""
    open: list[str] = field(default_factory=list)
    done: list[str] = field(default_factory=list)
    changelog: bool = False


@dataclass
class Plan:
    """The phases of tasks.md, and the headings of the phases that open no pull request."""

    phases: list[Phase]
    others: list[str]

    def by_letter(self, letter: str) -> Phase:
        return next(phase for phase in self.phases if phase.letter == letter)


def git(*args: str, check: bool = False) -> subprocess.CompletedProcess:
    result = subprocess.run(["git", *args], capture_output=True, text=True)
    if check and result.returncode:
        raise Blocked(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result


def gh_stack(*args: str, check: bool = False) -> subprocess.CompletedProcess:
    try:
        result = subprocess.run(
            ["gh", "stack", *args], capture_output=True, text=True, timeout=60
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        if check:
            raise Blocked(f"gh stack {' '.join(args)} failed: {error}") from error
        return subprocess.CompletedProcess(args, 1, "", str(error))
    if check and result.returncode:
        message = (result.stderr or result.stdout).strip()
        raise Blocked(f"gh stack {' '.join(args)} failed: {message}")
    return result


def slug(text: str, limit: int = 40) -> str:
    words = re.sub(r"[^a-z0-9]+", " ", text.lower()).split()
    out = ""
    for word in words:
        candidate = f"{out}-{word}" if out else word
        if len(candidate) > limit and out:
            break
        out = candidate
    return out[:limit]


def prefix_of(spec_dir: Path) -> str:
    """The ticket key or feature number that starts the name of the spec directory."""
    name = spec_dir.resolve().name.lower()
    found = PREFIX.match(name)
    return found.group(0) if found else slug(name)


def parse(text: str, prefix: str) -> Plan:
    phases: list[Phase] = []
    others: list[str] = []
    current: Phase | None = None
    for line in text.splitlines():
        if line.startswith("## "):
            current = None
            heading = HEADING.match(line)
            if not heading:
                continue
            title = PR_TITLE.match(heading.group(2))
            if not title:
                others.append(line.strip())
                continue
            current = Phase(
                int(heading.group(1)), title.group(1), title.group(2).strip()
            )
            phases.append(current)
            continue
        if current is None:
            continue
        found = FIELD.match(line.strip())
        if found:
            name, value = found.groups()
            if name == "Base":
                letter = BASE_LETTER.match(value.strip("` "))
                if letter:
                    current.base = letter.group(1)
                else:
                    ticked = re.search(r"`([^`]+)`", value)
                    current.trunk = ticked.group(1) if ticked else ""
            elif name == "Estimate":
                current.estimate = value
            elif name == "Jira":
                key = re.search(r"[A-Z][A-Z0-9]+-\d+", value)
                current.jira = key.group(0) if key else ""
            else:
                current.branch = value.strip("` ")
            continue
        task = TASK.match(line)
        if task:
            box, task_id, rest = task.groups()
            (current.open if box == " " else current.done).append(task_id)
            if CHANGELOG.search(rest):
                current.changelog = True
    for phase in phases:
        if not phase.branch:
            phase.branch = f"{prefix}-{phase.letter.lower()}-{slug(phase.title)}"
    return Plan(phases, others)


def tasks_path(spec_dir: Path) -> Path:
    return spec_dir / "tasks.md"


def plan_of(spec_dir: Path, text: str | None = None) -> Plan:
    if text is None:
        text = tasks_path(spec_dir).read_text()
    return parse(text, prefix_of(spec_dir))


def repo_path(path: Path) -> str:
    """The path of a file relative to the repository root, following symlinks."""
    top = git("rev-parse", "--show-toplevel", check=True).stdout.strip()
    return os.path.relpath(os.path.realpath(path), os.path.realpath(top))


def branch_exists(branch: str) -> bool:
    return (
        git("rev-parse", "--verify", "--quiet", f"refs/heads/{branch}").returncode == 0
    )


def current_branch() -> str:
    return git("branch", "--show-current").stdout.strip()


def open_on_branch(spec_dir: Path, phase: Phase) -> int | None:
    """The open tasks of a phase in tasks.md on its own branch, or None without a branch."""
    if not branch_exists(phase.branch):
        return None
    shown = git("show", f"{phase.branch}:{repo_path(tasks_path(spec_dir))}")
    if shown.returncode:
        return None
    return len(plan_of(spec_dir, shown.stdout).by_letter(phase.letter).open)


def finished(spec_dir: Path, phase: Phase) -> bool:
    return open_on_branch(spec_dir, phase) == 0


def in_scope(plan: Plan, scope: str) -> list[Phase]:
    return [p for p in plan.phases if scope == "all" or p.letter == scope]


def next_phase(spec_dir: Path, plan: Plan, scope: str) -> Phase | None:
    return next((p for p in in_scope(plan, scope) if not finished(spec_dir, p)), None)


def stack_json() -> dict:
    result = gh_stack("view", "--json")
    if result.returncode:
        return {}
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return {}


def feature_branch(plan: Plan) -> str:
    """The branch that holds the spec documents: the trunk of every stack of the feature."""
    branch = current_branch()
    if branch in {p.branch for p in plan.phases}:
        trunk = stack_json().get("trunk")
        if not trunk:
            raise Blocked(f"gh stack does not track the branch {branch}")
        return str(trunk)
    if not branch:
        raise Blocked("HEAD is detached: check out the feature branch first")
    return branch


def scope_of(value: str) -> str:
    value = value.strip()
    return "all" if value.lower() in ("", "all") else value.upper()


def check(spec_dir: Path, scope: str) -> None:
    plan = plan_of(spec_dir)
    if not plan.phases:
        if scope != "all":
            raise Blocked(
                f"tasks.md has no pull request phase, so phase {scope} does not exist; "
                "run without a phase"
            )
        return
    if plan.others:
        raise Blocked(
            "tasks.md mixes pull request phases with other phases: "
            + ", ".join(plan.others)
        )
    letters = [p.letter for p in plan.phases]
    if len(set(letters)) != len(letters):
        raise Blocked("two phases of tasks.md open the same pull request letter")
    for index, phase in enumerate(plan.phases):
        if phase.base and phase.base not in letters[:index]:
            raise Blocked(
                f"PR {phase.letter} stacks on PR {phase.base}, which is not an earlier phase"
            )
    if scope != "all" and scope not in letters:
        raise Blocked(f"tasks.md has no phase for PR {scope}")
    if gh_stack("--help").returncode:
        raise Blocked(f"tasks.md delivers pull request phases; {INSTALL}")
    if next_phase(spec_dir, plan, scope) is None:
        raise Blocked(
            "every pull request phase in scope has a branch with no open task"
        )


def merge_base(ref: str) -> str:
    return git("merge-base", ref, "HEAD", check=True).stdout.strip()


def is_ancestor(commit: str) -> bool:
    return git("merge-base", "--is-ancestor", commit, "HEAD").returncode == 0


def write_ledger(spec_dir: Path, base: str, letter: str | None) -> None:
    """Record the base commit, and the phase, at the top of the ledger.

    A ledger whose base commit is still an ancestor of HEAD belongs to a run
    that this one picks up: it keeps that base commit, so the review covers the
    work of both runs.
    """
    path = spec_dir / LEDGER
    text = path.read_text() if path.exists() else ""
    recorded = re.search(r"^Base commit: ([0-9a-f]{7,40})$", text, re.MULTILINE)
    phase_line = f"Phase: {letter}" if letter else None
    same_phase = phase_line is None or re.search(
        rf"^{re.escape(phase_line)}$", text, re.MULTILINE
    )
    if recorded and same_phase:
        if is_ancestor(recorded.group(1)):
            return
        path.write_text(text.replace(recorded.group(0), f"Base commit: {base}", 1))
        return
    header = f"# Implementation ledger\n\nBase commit: {base}\n"
    if phase_line:
        header += f"{phase_line}\n"
    path.write_text(header)


def start(spec_dir: Path, scope: str) -> str:
    plan = plan_of(spec_dir)
    if not plan.phases:
        write_ledger(
            spec_dir, git("rev-parse", "HEAD", check=True).stdout.strip(), None
        )
        return "-"
    phase = next_phase(spec_dir, plan, scope)
    if phase is None:
        return ""
    trunk = feature_branch(plan)
    parent = plan.by_letter(phase.base) if phase.base else None
    if branch_exists(phase.branch):
        git("checkout", "-q", phase.branch, check=True)
    elif parent:
        if not finished(spec_dir, parent):
            raise Blocked(
                f"PR {phase.letter} stacks on PR {parent.letter}: "
                f"implement PR {parent.letter} first, on {parent.branch}"
            )
        git("checkout", "-q", parent.branch, check=True)
        branches = [b.get("name") for b in stack_json().get("branches", [])]
        if not branches or branches[-1] != parent.branch:
            raise Blocked(
                f"PR {phase.letter} goes on top of {parent.branch}, which is not the "
                "top of its stack in gh stack view"
            )
        gh_stack("add", phase.branch, check=True)
    else:
        if current_branch() != trunk:
            git("checkout", "-q", trunk, check=True)
        gh_stack("init", "--base", trunk, phase.branch, check=True)
    base = merge_base(parent.branch if parent else trunk)
    write_ledger(spec_dir, base, phase.letter)
    return phase.letter


def left(spec_dir: Path, letter: str) -> int:
    text = tasks_path(spec_dir).read_text()
    if letter == "-":
        return sum(1 for line in text.splitlines() if OPEN_LINE.match(line))
    return len(plan_of(spec_dir, text).by_letter(letter).open)


def open_tasks(spec_dir: Path, scope: str) -> int:
    plan = plan_of(spec_dir)
    if not plan.phases:
        return left(spec_dir, "-")
    total = 0
    for phase in in_scope(plan, scope):
        on_branch = open_on_branch(spec_dir, phase)
        total += len(phase.open) if on_branch is None else on_branch
    return total


@dataclass
class Row:
    phase: Phase
    state: str
    parent: str
    lines: int | None
    open: list[str]
    done: list[str]
    pr: dict


def diff_lines(parent: str, branch: str) -> int | None:
    stat = git("diff", "--shortstat", f"{parent}...{branch}")
    if stat.returncode:
        return None
    return sum(int(n) for n in re.findall(r"(\d+) (?:insertion|deletion)", stat.stdout))


def pushed(branch: str) -> bool:
    return bool(git("branch", "-r", "--list", f"*/{branch}").stdout.strip())


def rows(spec_dir: Path, plan: Plan) -> tuple[str, list[Row]]:
    try:
        trunk = feature_branch(plan)
    except Blocked:
        trunk = current_branch() or "HEAD"
    prs = {
        str(b.get("name")): b.get("pr") or b.get("pullRequest") or {}
        for b in stack_json().get("branches", [])
    }
    out: list[Row] = []
    found_next = False
    states: dict[str, str] = {}
    for phase in plan.phases:
        parent = plan.by_letter(phase.base).branch if phase.base else trunk
        on_branch = None
        if branch_exists(phase.branch):
            shown = git("show", f"{phase.branch}:{repo_path(tasks_path(spec_dir))}")
            if not shown.returncode:
                on_branch = plan_of(spec_dir, shown.stdout).by_letter(phase.letter)
        source = on_branch or phase
        pr = prs.get(phase.branch) or {}
        if on_branch is not None and not on_branch.open:
            state = "pushed" if pr or pushed(phase.branch) else "implemented"
        elif not found_next and (
            not phase.base or states.get(phase.base) in ("implemented", "pushed")
        ):
            state, found_next = "next", True
        else:
            state = "to do"
        states[phase.letter] = state
        lines = diff_lines(parent, phase.branch) if on_branch is not None else None
        out.append(Row(phase, state, parent, lines, source.open, source.done, pr))
    return trunk, out


def table(spec_dir: Path) -> str:
    plan = plan_of(spec_dir)
    if not plan.phases:
        return "tasks.md has no pull request phase."
    _, found = rows(spec_dir, plan)
    lines = [
        "| PR | Title | Branch | Base | Changed lines | Estimate | Changelog | State |",
        "|----|-------|--------|------|---------------|----------|-----------|-------|",
    ]
    for row in found:
        p = row.phase
        size = "-" if row.lines is None else str(row.lines)
        base = f"PR {p.base}" if p.base else f"`{row.parent}`"
        lines.append(
            f"| {p.letter} | {p.title} | `{p.branch}` | {base} | {size} | "
            f"{p.estimate or '-'} | {'yes' if p.changelog else 'no'} | {row.state} |"
        )
    return "\n".join(lines)


def jira_site() -> str:
    path = Path("dev/jira.yml")
    if not path.exists():
        return ""
    found = re.search(r"^cloud:\s*[\"']?([^\"'\s#]+)", path.read_text(), re.MULTILINE)
    return found.group(1).rstrip("/") if found else ""


def page_data(spec_dir: Path) -> dict:
    plan = plan_of(spec_dir)
    text = tasks_path(spec_dir).read_text()
    title = re.search(r"^# Tasks:\s*(.+)$", text, re.MULTILINE)
    prefix = prefix_of(spec_dir)
    key = (
        prefix.upper()
        if re.fullmatch(r"[a-z]+-\d+", prefix)
        else spec_dir.resolve().name
    )
    trunk, found = rows(spec_dir, plan)
    site = jira_site()
    roots = {}
    for row in found:
        letter = row.phase.letter
        while plan.by_letter(letter).base:
            letter = plan.by_letter(letter).base
        roots.setdefault(letter, []).append(row)
    groups = []
    for members in roots.values():
        groups.append(
            {
                "iso": len(members) == 1,
                "prs": [
                    {
                        "l": r.phase.letter,
                        "n": r.phase.title,
                        "j": r.phase.jira,
                        "ju": f"{site}/browse/{r.phase.jira}"
                        if site and r.phase.jira
                        else "",
                        "b": r.phase.branch,
                        "s": r.state,
                        "lines": r.lines,
                        "est": r.phase.estimate,
                        "open": r.open,
                        "done": r.done,
                        "cl": r.phase.changelog,
                        "pr": r.pr.get("number") or "",
                        "pu": r.pr.get("url") or "",
                    }
                    for r in members
                ],
            }
        )
    named = {p.trunk for p in plan.phases if p.trunk}
    return {
        "key": key,
        "title": title.group(1).strip() if title else spec_dir.resolve().name,
        "trunk": ", ".join(sorted(named)) or "trunk",
        "feature": trunk,
        "updated": date.today().isoformat(),
        "groups": groups,
    }


def page(spec_dir: Path, out: Path | None) -> Path:
    data = page_data(spec_dir)
    target = out or VIEW_DIR / f"{spec_dir.resolve().name}-stack.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data).replace("<", "\\u003c")
    rendered = (
        TEMPLATE.read_text()
        .replace("__TITLE__", html.escape(f"{data['key']} delivery stack"))
        .replace("__STACK_DATA__", payload)
    )
    target.write_text(rendered)
    return target.resolve()


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] not in (
        "check",
        "start",
        "next",
        "left",
        "open",
        "table",
        "page",
    ):
        print(__doc__, file=sys.stderr)
        return 2
    command, spec_dir = argv[0], Path(argv[1])
    extra = argv[2] if len(argv) > 2 else ""
    if command == "page":
        # The page is a view: a failure never stops the run that asked for it.
        try:
            print(page(spec_dir, Path(extra) if extra else None))
        except Exception as error:  # noqa: BLE001
            print(f"no tracking page: {error}", file=sys.stderr)
        return 0
    try:
        if command == "check":
            check(spec_dir, scope_of(extra))
        elif command == "start":
            print(start(spec_dir, scope_of(extra)), end="")
        elif command == "next":
            plan = plan_of(spec_dir)
            found = next_phase(spec_dir, plan, scope_of(extra)) if plan.phases else None
            print(found.letter if found else "", end="")
        elif command == "left":
            print(left(spec_dir, extra or "-"), end="")
        elif command == "open":
            print(open_tasks(spec_dir, scope_of(extra)), end="")
        else:
            print(table(spec_dir))
    except Blocked as error:
        print(f"BLOCKED: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
