---
description: Implement the tasks of a spec directory — chunk by chunk, with a review and a final report, on one branch per pull request when tasks.md splits the feature — by running the opsmill-implement workflow. Picks up from an existing tasks.md.
---

## User Input

```text
$ARGUMENTS
```

You **MUST** consider the user input before proceeding (if not empty). The user input is optional and may name the spec directory to implement (for example `specs/008-foo`).

## Outline

The `opsmill-implement` workflow holds the implementation logic: its phases, their order, and when the chunk phase is repeated and how often. Read it in `.specify/workflows/opsmill-implement/workflow.yml`.

This command only **starts that workflow, follows it, and reports its result**. Do not run the phases yourself, and do not write or correct the code: each phase runs as its own agent process, started by Spec Kit.

### 1. Check that the workflow can run

Run from the repository root:

```bash
specify workflow info opsmill-implement
```

If it fails, stop and tell the user to install a bundle: `specify bundle install opsmill-sdd`, or `specify bundle install opsmill-jira` in a repo that tracks its work in Jira. `opsmill-jira` includes `opsmill-sdd`, so a repo installs only one of them.

### 2. Start the workflow

Resolve the spec directory: the one that the user input names, otherwise the most recently modified directory under `specs/` that has a `tasks.md`. If there is none, stop and tell the user to run `speckit.opsmill.prep` first.

Start the workflow from the repository root, with that directory:

```bash
specify workflow run opsmill-implement -i "spec_dir=<spec directory>"
```

Start it as a **background** shell command: a run takes several minutes, more than a foreground command may take.

**Pull requests.** When the phases of `tasks.md` declare a `**Branch**` line, the feature is delivered as stacks of pull requests, one phase per pull request, and one run implements one stack:

- Start the run from the branch that holds the spec documents, or from a branch of the stack to continue. The workflow creates the branch of each pull request with `gh stack`, which needs the GitHub CLI and its extension: `gh extension install github/gh-stack`.
- The workflow implements a pull request, runs the automated review of that pull request, then stacks the next one. It does not wait for a person to review a pull request.
- The branches stay local. `speckit.opsmill.deliver` opens the pull requests when the user asks for it.
- `python3 .specify/extensions/opsmill/scripts/python/delivery.py status <spec directory>` lists the stacks, their branches and their open tasks.

Each phase is a separate agent process, which does not inherit the approvals of this session. It can use only the tools allowed beforehand: in the `permissions.allow` list of the Claude Code settings (`.claude/settings.json` or `.claude/settings.local.json` of the repo, or `~/.claude/settings.json`), or in `SPECKIT_INTEGRATION_CLAUDE_EXTRA_ARGS`, for example `--allowedTools Read Edit Write Glob Grep Skill Task TodoWrite 'Bash(git:*)'` plus the commands that run the repo's tests. The opsmill-speckit README lists what the phases need. A phase that is refused the commands that run the tests cannot prove that they pass, and the run ends `INCOMPLETE`.

### 3. Follow the run

The command prints one line when a step starts, such as `▸ [chunk] speckit.opsmill.implement-chunk …`, and a `Status:` line when the run ends. Between them, it prints the text that each phase wrote.

Watch the output of the command for the lines that match this pattern, and for nothing else:

```text
▸ \[([a-z_-]+(:[0-9]+)?:)*(chunk|review|report)(:[0-9]+)?\]|^Status:
```

In Claude Code, that is the `Monitor` tool on the output file of the background command, with `grep -E --line-buffered` and this pattern. Do not add words such as `error` or `failed` to the pattern: the phases write them in their own text, and each match would interrupt you for nothing.

In Claude Code, give the `Monitor` the longest duration it accepts, 30 minutes (`timeout_ms: 1800000`): in a session in the default permission mode, the user approves each watch that you start. The watch can still end before the run does. Start it again without reporting a phase twice or missing one: list the matching lines that the file already holds with `grep -nE '<pattern>' <output file>`, report those that you have not reported yet, then watch `tail -n +<line number of the last match plus 1> -f <output file>` with the same `grep`. Tell the user in one short line that the watch restarted, since they may be asked to approve it.

Each line that the pattern lets through, except the `Status:` line, is the start of a phase. Tell the user which phase started, in one short line:

| Step in the output | Phase |
|---|---|
| `chunk` | Implementing the next chunk of `tasks.md`. A later pass, such as `chunks:chunk:1`, is the next chunk |
| `review` | Reviewing everything that the chunks changed. For a stack, the review of one pull request: a later pass, such as `phases:review:1`, is the review of the next pull request |
| `report` | Writing the report |

**When the `Status:` line arrives, stop the watch first**, so that it sends you nothing after the report. Then go to step 4, and write the report once.

### 4. Report the result

Read the result of the run:

```bash
python3 .specify/extensions/opsmill/scripts/python/workflow_result.py
```

It prints the status of the run, how many chunks started, the `STATUS:` line of the report phase, and the reason of a run that stopped. For a stack, it also prints a `scope -> SCOPE: …` line: the phases that the run implemented, the name of its report file, and `STACKS_LEFT`, the number of other stacks that still have open tasks.

It also prints one `coverage:` line for each quality gate that ran. A line that does not say `full` reports a critique or a review of reduced coverage, with the command that installs the full one: copy that line as it is, as the first line of your summary.

- **`completed`**: every task is done, every new or modified test that the project can run locally passed, and a review took place. E2E tests that the project cannot run locally are deferred to CI: the report lists them.
- **`failed`, with an `INCOMPLETE:` line**: the report phase ended with `STATUS: INCOMPLETE`: tasks are left, a test has no proof of a passing run, or no review took place. Or the report phase ended with `STATUS: DONE` while `tasks.md` still has unticked tasks.
- **`failed`, with a `BLOCKED:` line**: the run stopped before a chunk. The spec directory lacks `spec.md`, `plan.md` or `tasks.md`, the working tree has uncommitted changes, or the branch of a pull request could not be prepared: `gh stack` is not installed or refused the branch, or `tasks.md` declares a delivery plan that does not pass its check. Tell the user what to do, for example to commit or remove the changes, then to run this command again.
- **`failed`, without one of these lines**: a phase could not complete. Name the step and quote the error. The result gives only an exit code for an agent phase, such as `Command exited with code 1`: read the end of the output file of the background command, above the `Status:` line, and quote the error that the phase printed there.

Then print a summary of 4 to 6 lines from the report file, `<spec-dir>/opsmill-implement-report.md` unless the `SCOPE` line names another one: its header, the outcome counts, the `coverage: review` line of the result, and the first suggested next step. For a stack, name its branches from the bottom to the top, and say how many stacks are left to implement. A run that stopped before the report phase has no report: summarize the result alone, with the step that failed and its error.

**Machine-readable status line (REQUIRED).** The **final line** of your output MUST be exactly:

`STATUS: <DONE|INCOMPLETE|BLOCKED> | SPEC_DIR: <absolute spec-dir path> | REVIEW: <plugin|command|fallback|none|n/a> | REASON: <short reason or n/a>`

- When the result holds a `report -> STATUS: …` line, your final line is that line from `STATUS:` on, unchanged. When the result also holds an `INCOMPLETE:` line and the report line says `DONE`, replace `DONE` with `INCOMPLETE` and put that `INCOMPLETE:` line in `REASON`.
- `STATUS: BLOCKED` — the run stopped before the report phase. `REVIEW` is `n/a`, and `REASON` quotes the `BLOCKED:` line or the error.

Keep this as the literal last line, unwrapped.

Do **not** open a pull request, push, or start a new feature. The user takes it from there: `speckit.opsmill.deliver` opens the pull requests of a stack.
