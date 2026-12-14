#!/usr/bin/env python3
"""Read the delivery plan of a feature from tasks.md, and prepare the branch of each pull request.

Usage:
    delivery.py check TASKS_MD [--before REV]   check the delivery plan that tasks.md declares
    delivery.py start SPEC_DIR                  check out the branch of the next pull request
    delivery.py left SPEC_DIR [--phase]         count the open tasks of the stack, or of its current phase
    delivery.py base SPEC_DIR                   print the commit that the current pull request starts from
    delivery.py scope SPEC_DIR                  print the phases and the report file of the current stack
    delivery.py status SPEC_DIR                 list the stacks, their branches and their open tasks

A feature delivered as several pull requests has one `## Phase` per pull
request in tasks.md. Each phase declares its branch and its base:

    ## Phase 2: PR B — Branch cleanup

    **Branch**: `ifc-2167-b-branch-cleanup`
    **Base**: PR A
    **Changelog**: none — nothing that a user can notice

`**Base**: trunk` starts a stack, on the branch that holds the spec documents.
`**Base**: PR A` puts the pull request on top of PR A, in the same stack. The
branches are created with `gh stack`.

A tasks.md that declares no branch is delivered as one pull request, on the
current branch: every command then counts the whole file as one phase, and
`start` changes nothing.
"""

import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

TASKS = "tasks.md"
REPORT = "opsmill-implement-report"
TRUNK = "trunk"
PHASE = re.compile(r"^## Phase (\d+): (.+?)\s*$")
SECTION = re.compile(r"^## ")
LABEL = re.compile(r"^PR ([A-Z][A-Z0-9]*)\b")
BRANCH = re.compile(r"^\*\*Branch\*\*:\s*`?([^`\s]+)`?\s*$")
BASE = re.compile(r"^\*\*Base\*\*:\s*(trunk|PR ([A-Z][A-Z0-9]*))\.?\s*$", re.IGNORECASE)
CHANGELOG = re.compile(r"^\*\*Changelog\*\*:\s*(none|required)\b", re.IGNORECASE)
OPEN_TASK = re.compile(r"^\s*- \[ \]")
TASK_ID = re.compile(r"^\s*- \[[ xX]\] (T\d+)\b")
INSTALL = "gh extension install github/gh-stack"


class Blocked(Exception):
    """The delivery plan, or the state of the repository, stops the command."""


@dataclass(frozen=True)
class Phase:
    """One `## Phase` of tasks.md, which is one pull request when it declares a branch."""

    number: int
    title: str
    lines: tuple[str, ...]

    @property
    def heading(self) -> str:
        return f"Phase {self.number}: {self.title}"

    @property
    def label(self) -> str | None:
        found = LABEL.match(self.title)
        return found.group(1) if found else None

    @property
    def branch(self) -> str | None:
        return self._first(BRANCH, 1)

    @property
    def base(self) -> str | None:
        """`trunk`, or the label of the pull request below this one."""
        found = self._match(BASE)
        if not found:
            return None
        return found.group(2).upper() if found.group(2) else TRUNK

    @property
    def changelog(self) -> str | None:
        return self._first(CHANGELOG, 1)

    @property
    def open_tasks(self) -> int:
        return sum(1 for line in self.lines if OPEN_TASK.match(line))

    @property
    def task_ids(self) -> list[str]:
        return [found.group(1) for line in self.lines if (found := TASK_ID.match(line))]

    def _match(self, pattern: re.Pattern) -> re.Match | None:
        return next((found for line in self.lines if (found := pattern.match(line))), None)

    def _first(self, pattern: re.Pattern, group: int) -> str | None:
        found = self._match(pattern)
        return found.group(group) if found else None


@dataclass(frozen=True)
class Plan:
    """The phases of one tasks.md."""

    text: str
    phases: tuple[Phase, ...]

    @classmethod
    def parse(cls, text: str) -> "Plan":
        phases: list[Phase] = []
        current: tuple[int, str, list[str]] | None = None
        for line in text.splitlines():
            found = PHASE.match(line)
            if found or SECTION.match(line):
                if current:
                    phases.append(Phase(current[0], current[1], tuple(current[2])))
                current = (int(found.group(1)), found.group(2), []) if found else None
            elif current:
                current[2].append(line)
        if current:
            phases.append(Phase(current[0], current[1], tuple(current[2])))
        return cls(text, tuple(phases))

    @property
    def declared(self) -> bool:
        """Whether tasks.md splits the feature into pull requests."""
        return any(phase.branch or phase.base for phase in self.phases)

    @property
    def open_tasks(self) -> int:
        return sum(1 for line in self.text.splitlines() if OPEN_TASK.match(line))

    @property
    def task_ids(self) -> set[str]:
        return {
            found.group(1)
            for line in self.text.splitlines()
            if (found := TASK_ID.match(line))
        }

    def phase(self, number: int) -> Phase | None:
        return next((phase for phase in self.phases if phase.number == number), None)

    def labelled(self, label: str) -> Phase | None:
        return next((phase for phase in self.phases if phase.label == label), None)

    def on_branch(self, branch: str) -> Phase | None:
        return next((phase for phase in self.phases if phase.branch == branch), None)

    def stacks(self) -> list[list[Phase]]:
        """The pull requests of each stack, bottom to top, in the order of their first phase."""
        stacks = []
        for root in self.phases:
            if root.base != TRUNK:
                continue
            stack = [root]
            while above := next(
                (phase for phase in self.phases if phase.base == stack[-1].label), None
            ):
                stack.append(above)
            stacks.append(stack)
        return stacks

    def stack_of(self, phase: Phase) -> list[Phase]:
        return next(stack for stack in self.stacks() if phase in stack)

    def errors(self) -> list[str]:
        """What stops this plan from being delivered as stacks of pull requests."""
        errors = []
        for phase in self.phases:
            missing = [
                name
                for name, value in (
                    ("a `PR <letter> — <title>` heading", phase.label),
                    ("a **Branch** line", phase.branch),
                    ("a **Base** line (`trunk` or `PR <letter>`)", phase.base),
                    ("a **Changelog** line (`none — <reason>` or `required — <change>`)", phase.changelog),
                    ("a task", phase.task_ids),
                )
                if not value
            ]
            errors += [f"{phase.heading}: lacks {name}" for name in missing]
        for name, values in (
            ("label", [phase.label for phase in self.phases if phase.label]),
            ("branch", [phase.branch for phase in self.phases if phase.branch]),
        ):
            errors += [
                f"{value} is the {name} of several phases"
                for value in sorted({value for value in values if values.count(value) > 1})
            ]
        seen: list[str] = []
        based: list[str] = []
        for phase in self.phases:
            if phase.branch and not valid_branch(phase.branch):
                errors.append(f"{phase.heading}: `{phase.branch}` is not a valid branch name")
            if phase.base and phase.base != TRUNK:
                if phase.base not in seen:
                    errors.append(
                        f"{phase.heading}: its base PR {phase.base} is not a phase above it in tasks.md"
                    )
                if phase.base in based:
                    errors.append(
                        f"PR {phase.base} is the base of several pull requests: a stack is one line of pull requests"
                    )
                based.append(phase.base)
            if phase.label:
                seen.append(phase.label)
        return errors


def git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=check)


def valid_branch(name: str) -> bool:
    return git("check-ref-format", "--branch", name, check=False).returncode == 0


def branch_exists(name: str) -> bool:
    return git("rev-parse", "--verify", "--quiet", f"refs/heads/{name}", check=False).returncode == 0


def current_branch() -> str:
    return git("branch", "--show-current").stdout.strip()


def checkout(branch: str) -> None:
    if current_branch() == branch:
        return
    result = git("checkout", "--quiet", branch, check=False)
    if result.returncode != 0:
        raise Blocked(f"cannot check out {branch}: {result.stderr.strip()}")


def gh_stack(*args: str) -> str:
    """Run one `gh stack` command, which fails with its own message."""
    try:
        result = subprocess.run(["gh", "stack", *args], capture_output=True, text=True)
    except FileNotFoundError:
        raise Blocked(f"the gh command is not installed; install GitHub CLI, then run: {INSTALL}") from None
    if result.returncode != 0:
        reason = (result.stderr or result.stdout).strip() or f"exit code {result.returncode}"
        if "unknown command" in reason:
            reason = f"the gh stack extension is not installed; run: {INSTALL}"
        raise Blocked(f"gh stack {' '.join(args)} failed: {reason}")
    return result.stdout


def stack_trunk() -> str | None:
    """The trunk of the stack that holds the current branch."""
    try:
        return json.loads(gh_stack("view", "--json")).get("trunk")
    except (Blocked, json.JSONDecodeError):
        return None


@dataclass(frozen=True)
class Delivery:
    """The delivery plan of one spec directory, read with the state of its branches."""

    tasks: Path
    plan: Plan

    @classmethod
    def of(cls, spec_dir: str) -> "Delivery":
        tasks = Path(spec_dir) / TASKS
        if not tasks.is_file():
            raise Blocked(f"{tasks} is missing")
        return cls(tasks, Plan.parse(tasks.read_text()))

    def in_git(self) -> str:
        """The path of tasks.md in the repository, through a symlinked spec folder."""
        root = Path(git("rev-parse", "--show-toplevel").stdout.strip()).resolve()
        return os.path.relpath(self.tasks.resolve(), root)

    def open_tasks(self, phase: Phase) -> int:
        """The open tasks of a phase, as its own branch records them once it exists.

        Each pull request ticks its tasks on its own branch, and a branch of
        another stack does not hold those ticks.
        """
        if phase.branch and branch_exists(phase.branch):
            shown = git("show", f"{phase.branch}:{self.in_git()}", check=False)
            recorded = Plan.parse(shown.stdout).phase(phase.number) if shown.returncode == 0 else None
            if recorded:
                return recorded.open_tasks
        return phase.open_tasks

    def current(self) -> Phase | None:
        return self.plan.on_branch(current_branch())

    def pending(self) -> tuple[list[Phase], Phase] | None:
        """The first stack that has open tasks, and its first phase that has some."""
        for stack in self.plan.stacks():
            for phase in stack:
                if self.open_tasks(phase):
                    return stack, phase
        return None

    def checked(self) -> "Delivery":
        errors = self.plan.errors()
        if errors:
            raise Blocked("; ".join(errors))
        return self

    def trunk(self) -> str:
        """The branch that the stacks of this feature start from."""
        here = current_branch()
        for phase in self.plan.phases:
            if phase.branch and branch_exists(phase.branch):
                checkout(phase.branch)
                found = stack_trunk()
                if found:
                    return found
        checkout(here)
        if not here:
            raise Blocked("HEAD is detached: check out the branch that holds the spec documents")
        return here

    def start(self) -> str:
        """Check out the branch of the next pull request, created when it does not exist."""
        if not self.plan.declared:
            return ""
        pending = self.checked().pending()
        if not pending:
            return ""
        _, phase = pending
        if branch_exists(phase.branch):
            checkout(phase.branch)
        elif phase.base == TRUNK:
            trunk = self.trunk()
            checkout(trunk)
            gh_stack("init", "--base", trunk, phase.branch)
        else:
            below = self.plan.labelled(phase.base)
            if not branch_exists(below.branch):
                raise Blocked(
                    f"{phase.heading} is based on PR {below.label}, whose branch {below.branch} does not exist"
                )
            checkout(below.branch)
            gh_stack("add", phase.branch)
        return phase.heading

    def left(self, phase_only: bool) -> int:
        if not self.plan.declared:
            return self.plan.open_tasks
        phase = self.current()
        if not phase:
            return sum(self.open_tasks(each) for each in self.plan.phases)
        if phase_only:
            return phase.open_tasks
        return sum(self.open_tasks(each) for each in self.plan.stack_of(phase))

    def base(self) -> str:
        """The commit that the diff of the current pull request starts from."""
        phase = self.current() if self.plan.declared else None
        if not phase:
            return os.environ.get("BASE", "")
        below = self.plan.labelled(phase.base).branch if phase.base != TRUNK else stack_trunk()
        if not below:
            raise Blocked(f"gh stack does not track {phase.branch}: its base is unknown")
        return git("merge-base", "HEAD", below).stdout.strip()

    def scope(self) -> str:
        phase = self.current() if self.plan.declared else None
        if not phase:
            return ""
        stacks = self.plan.stacks()
        stack = self.plan.stack_of(phase)
        report = REPORT if stack[0] == stacks[0][0] else f"{REPORT}-pr-{stack[0].label.lower()}"
        others = sum(
            1
            for other in stacks
            if other[0] != stack[0] and any(self.open_tasks(each) for each in other)
        )
        numbers = ",".join(str(each.number) for each in stack)
        return f"SCOPE: phases={numbers} | REPORT: {report}.md | STACKS_LEFT: {others}"

    def status(self) -> list[str]:
        if not self.plan.declared:
            return [f"one pull request on the current branch | {self.plan.open_tasks} open tasks"]
        lines = []
        for index, stack in enumerate(self.checked().plan.stacks(), start=1):
            lines.append(f"stack {index}: {len(stack)} pull requests")
            for phase in stack:
                state = "created" if branch_exists(phase.branch) else "not created"
                lines.append(
                    f"  {phase.heading} | {phase.branch} ({state}) | base: "
                    f"{TRUNK if phase.base == TRUNK else 'PR ' + phase.base} | "
                    f"changelog: {phase.changelog.lower()} | {self.open_tasks(phase)} open tasks"
                )
        return lines


def check(tasks: str, before: str | None) -> str:
    """Check the plan of a tasks.md, and that it kept every task of an earlier revision."""
    path = Path(tasks)
    if not path.is_file():
        raise Blocked(f"{path} is missing")
    delivery = Delivery(path, Plan.parse(path.read_text()))
    if not delivery.plan.declared:
        raise Blocked(f"{path} declares no **Branch** and no **Base**: it does not split the feature")
    delivery.checked()
    if before:
        shown = git("show", f"{before}:{delivery.in_git()}", check=False)
        lost = sorted(Plan.parse(shown.stdout).task_ids - delivery.plan.task_ids)
        if shown.returncode == 0 and lost:
            raise Blocked(f"the delivery plan lost these tasks: {', '.join(lost)}")
    stacks = delivery.plan.stacks()
    return f"ok: {len(delivery.plan.phases)} pull requests in {len(stacks)} stacks"


def main() -> int:
    arguments = sys.argv[1:]
    flags = {flag for flag in arguments if flag == "--phase"}
    before = None
    if "--before" in arguments:
        index = arguments.index("--before")
        before = arguments[index + 1] if index + 1 < len(arguments) else None
        arguments = arguments[:index] + arguments[index + 2 :]
    positional = [argument for argument in arguments if argument not in flags]
    if len(positional) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    command, target = positional
    try:
        if command == "check":
            print(check(target, before))
        elif command == "start":
            print(Delivery.of(target).start(), end="")
        elif command == "left":
            print(Delivery.of(target).left(bool(flags)), end="")
        elif command == "base":
            print(Delivery.of(target).base(), end="")
        elif command == "scope":
            print(Delivery.of(target).scope(), end="")
        elif command == "status":
            print("\n".join(Delivery.of(target).status()))
        else:
            print(__doc__, file=sys.stderr)
            return 2
    except Blocked as blocked:
        print(f"BLOCKED: {blocked}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
