---
description: Run the full speckit workflow end-to-end — specify, plan, critique, tasks, delivery plan, implement, review — by running the opsmill-auto workflow, which makes all decisions autonomously. Stops before extract; run that manually.
---

## User Input

```text
$ARGUMENTS
```

You **MUST** consider the user input before proceeding (if not empty). The user input is the feature description, or the URL of the ticket or PRD.

## Outline

The `opsmill-auto` workflow holds the logic of the full pipeline: it runs the `opsmill-prep` workflow, then the `opsmill-implement` workflow when the spec is ready. Read the three files in `.specify/workflows/`: each states its phases, their order, and when a phase is repeated and how often.

This command only **starts that workflow, follows it, and reports its result**. Do not run the phases yourself, and do not write or correct the spec artifacts or the code: each phase runs as its own agent process, started by Spec Kit. Nobody is asked anything during the run.

### 1. Check that the workflow can run

Run from the repository root:

```bash
specify workflow info opsmill-auto
```

If it fails, stop and tell the user to install a bundle: `specify bundle install opsmill-sdd`, or `specify bundle install opsmill-jira` in a repo that tracks its work in Jira. `opsmill-jira` includes `opsmill-sdd`, so a repo installs only one of them.

### 2. Start the workflow

The workflow takes the user input as its `spec` input, verbatim.

**Pick up a run that the implementation left incomplete**, only when the user input is empty or names the feature directory recorded in `.specify/feature.json`. Any other user input is a new request: skip to "Otherwise, start a new run", even when an earlier run is incomplete. First run `python3 .specify/extensions/opsmill/scripts/python/workflow_result.py`. When it reports a run that ended `failed` with an `INCOMPLETE:` line, and `.specify/feature.json` points to a feature directory that holds `spec.md`, `plan.md` and `tasks.md`, the preparation of that feature is done. Do not start `opsmill-auto` again, and do not use `specify workflow resume`: it restarts at the step that failed, the final check, and runs no chunk. Start the implementation again on that directory instead, as a background shell command, then follow it and report it as described in steps 3 and 4:

```bash
specify workflow run opsmill-implement -i "spec_dir=<feature directory>"
```

Otherwise, start a new run. When the user input is empty, stop and ask the user to describe the feature, or to give the URL of the ticket or PRD.

1. Write the user input, verbatim, to a file **outside the repository**: in your scratchpad directory when you have one, otherwise in the system temporary directory. The workflow commits after each phase, and a file inside the repository would end up in those commits.
2. Start the workflow from the repository root, with the path of that file:

   ```bash
   specify workflow run opsmill-auto -i "spec=$(cat <path of the request file>)"
   ```

   Start it as a **background** shell command: a run takes a quarter of an hour or more, more than a foreground command may take.

Each phase is a separate agent process, which does not inherit the approvals of this session. It can use only the tools allowed beforehand: in the `permissions.allow` list of the Claude Code settings (`.claude/settings.json` or `.claude/settings.local.json` of the repo, or `~/.claude/settings.json`), or in `SPECKIT_INTEGRATION_CLAUDE_EXTRA_ARGS`, for example `--allowedTools Read Edit Write Glob Grep Skill Task TodoWrite 'Bash(git:*)'` plus the commands that run the repo's tests. The opsmill-speckit README lists what the phases need. A phase that is refused the commands that run the tests cannot prove that they pass, and the run ends `INCOMPLETE`.

### 3. Follow the run

The command prints one line when a step starts, such as `▸ [plan] speckit.plan …`, and a `Status:` line when the run ends. Between them, it prints the text that each phase wrote.

Watch the output of the command for the lines that match this pattern, and for nothing else:

```text
▸ \[([a-z_-]+(:[0-9]+)?:)*(specify|realign|plan|plan-after-realign|replan|critique|tasks|align|delivery|chunk|review|report)(:[0-9]+)?\]|^Status:
```

In Claude Code, that is the `Monitor` tool on the output file of the background command, with `grep -E --line-buffered` and this pattern. Do not add words such as `error` or `failed` to the pattern: the phases write them in their own text, and each match would interrupt you for nothing.

In Claude Code, give the `Monitor` the longest duration it accepts, 30 minutes (`timeout_ms: 1800000`): in a session in the default permission mode, the user approves each watch that you start. The watch can still end before the run does. Start it again without reporting a phase twice or missing one: list the matching lines that the file already holds with `grep -nE '<pattern>' <output file>`, report those that you have not reported yet, then watch `tail -n +<line number of the last match plus 1> -f <output file>` with the same `grep`. Tell the user in one short line that the watch restarted, since they may be asked to approve it.

Each line that the pattern lets through, except the `Status:` line, is the start of a phase. Tell the user which phase started, in one short line:

| Step in the output | Phase |
|---|---|
| `specify` | Writing the spec |
| `realign` | Correcting the spec after the alignment check found drift (a remediation pass) |
| `plan` | Planning |
| `plan-after-realign` | Updating the plan to match the corrected spec, in a remediation pass |
| `replan` | Reworking the plan after a `RETHINK` critique |
| `critique` | Critique of the spec and the plan |
| `tasks` | Generating the tasks |
| `align` | Checking the spec against the request |
| `delivery` | Deciding whether the feature is one pull request or several, and splitting `tasks.md` into one phase per pull request |
| `chunk` | Implementing the next chunk of `tasks.md` |
| `review` | Reviewing everything that the chunks changed. For a stack of pull requests, the review of one pull request, before the next one is stacked on it |
| `report` | Writing the implementation report |

A step of a repeated pass carries the pass number, for example `design:critique:1` for the second critique, or `phases:review:1` for the review of the second pull request of a stack.

**When the `Status:` line arrives, stop the watch first**, so that it sends you nothing after the report. Then go to step 4, and write the report once.

### 4. Report the result

Read the result of the run:

```bash
python3 .specify/extensions/opsmill/scripts/python/workflow_result.py
```

It prints the status of the run, how many times each phase started, the last verdict of the critique (`prep.critique`), of the alignment check (`prep.alignment`), of the delivery plan (`prep.delivery`) and of the implementation (`implement.report`), and the reason of a run that stopped.

When the delivery plan says `DELIVERY: STACKED`, the feature is several pull requests, one phase of `tasks.md` each. The implementation then builds **the first stack** only, with one branch per pull request, created with `gh stack`. The `SCOPE` line of the result gives the phases that it implemented and `STACKS_LEFT`, the number of stacks that `speckit.opsmill.implement` still has to implement, one run each.

It also prints one `coverage:` line for each quality gate that ran. A line that does not say `full` reports a critique or a review of reduced coverage, with the command that installs the full one: copy that line as it is, as the first line of your summary.

- **`completed`**: no critique asked for a rethink and the alignment check found no significant drift, every task is done, every new or modified test that the project can run locally passed (E2E tests that it cannot run locally are deferred to CI), and a review took place. The `coverage:` lines say whether a critique ran and how deep the review was, and an alignment verdict of `SKIPPED` means that the spec was not checked against a PRD.
- **`failed`, with a `BLOCKED:` line**: the working tree had uncommitted changes, the alignment check could not read the PRD that the request points to, the critique, the alignment or the delivery phase printed no verdict line, the delivery plan did not pass its check, the preparation reached one of its limits, or the implementation could not start or could not prepare the branch of a pull request. Nothing was implemented on a spec that is not ready.
- **`failed`, with an `INCOMPLETE:` line**: the implementation ended with tasks left, a test without proof of a passing run, or no review, or the report said `DONE` while `tasks.md` still had unticked tasks. The reason is in `opsmill-implement-report.md` and in the `INCOMPLETE:` line.
- **`failed`, without one of these lines**: a phase could not complete. Name the step and quote the error. The result gives only an exit code for an agent phase, such as `Command exited with code 1`: read the end of the output file of the background command, above the `Status:` line, and quote the error that the phase printed there.

Then give a brief summary, from that result and from the files of the feature directory recorded in `.specify/feature.json` (`alignment-check.md`, the latest report in `critiques/` when a critique ran, `tasks.md`, `opsmill-implement-report.md`):

- Feature name and spec directory
- Whether the alignment check required remediation passes, and how many (`realign` in the phases started)
- Number of tasks completed
- The delivery plan: one pull request, or the pull requests of each stack with their branches, and the stacks that are left to implement
- The review findings that were fixed, and those that were deferred
- **Coverage of the quality gates (REQUIRED).** The `coverage:` lines of the result, as they are. A line that does not say `full` leads the summary: a degraded run must never read as a fully-gated one.
- The notable decisions that the phases made autonomously, as the reports record them

Do **not** retry a run that stopped (a run that ended `INCOMPLETE` is picked up by a call of this command without input, or with the feature directory, as step 2 describes; a run that ended `BLOCKED` starts again from a new request once its cause is fixed), open a pull request, push, run extraction, or start a new feature. The user takes it from there: `speckit.opsmill.deliver` opens the pull requests of a stack, and extraction (`/speckit.opsmill.extract`) is a manual follow-up, so that the user can read the implementation report first.
