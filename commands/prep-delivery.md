---
description: Phase of the opsmill-prep workflow — decide whether the feature is one pull request or several, split tasks.md into one phase per pull request, and report the delivery plan.
---

## User Input

```text
$ARGUMENTS
```

## Outline

You run **one phase** of the `opsmill-prep` workflow: **Delivery plan**. The workflow file (`.specify/workflows/opsmill-prep/workflow.yml`) runs the other phases as separate steps, so do only what this file describes, then stop.

Nobody can answer a question during this run. Wherever a choice comes up, use your best judgment and continue.

Do not commit: the workflow commits what this phase wrote. Do not create a branch, push, or open a pull request: the implementation creates the branches, and the user opens the pull requests.

Ignore the user input. The feature directory is the `feature_directory` recorded in `.specify/feature.json`. Read its `spec.md`, `plan.md` and `tasks.md`, then the project context files that exist: `AGENTS.md`, `CLAUDE.md`, the constitution, and the project's rules for branches, pull requests and changelog entries.

A reviewer reads one pull request at a time. This phase decides which pull requests the feature becomes, so that each one is a change that a reviewer can read in one sitting, and so that the implementation can build each one on its own branch.

### 1. Estimate the size of the feature

Estimate the number of changed lines of the whole feature, added and removed, tests included. Use the files that `plan.md` lists and the tasks of `tasks.md`, and the size of similar code in the repository.

- **About 500 changed lines or fewer:** the feature is one pull request, on the feature branch. Go to step 4 with `DELIVERY: SINGLE`, and leave `tasks.md` as it is.
- **More:** split the feature, in steps 2 and 3.

### 2. Split the feature into pull requests

Apply every rule:

1. **One reviewable change per pull request.** A pull request has one concern and about 500 changed lines at most, tests included. Split a larger one.
2. **Every task is in exactly one pull request.** Keep the ID, the text, the checkbox and the `[P]` and `[US<n>]` markers of each task. Do not drop a task and do not rewrite one. A setup or foundational task goes in the first pull request that needs it.
3. **Tests go with the code they cover.** A test task is in the same pull request as the code it tests. A shared test helper goes in the first pull request whose tests use it. A documentation task goes in the pull request that changes the behavior it documents.
4. **Each pull request leaves the product working.** The pull requests of a stack merge from the bottom. After each merge the product must behave correctly: no pull request removes a behavior, or stops using it, before a pull request at or below it provides the replacement. Put the pull requests that prepare a change below the one that switches the product to it.
5. **The base follows the dependencies.** A pull request is based on the pull request whose code it needs. A pull request that needs none of the others is based on the trunk: it starts its own stack, and it can be reviewed and merged before or after the others. A stack is one line of pull requests, so a pull request is the base of one pull request at most.
6. **A changelog entry only for a change that a user can notice.** A pull request needs a changelog entry when a user or an operator can notice its change once it is merged, without the pull requests above it. A pull request that only prepares a later change needs none.
   - Move an existing changelog task to the pull request whose change it announces.
   - When one changelog task announces changes that several pull requests deliver, replace it with one task per pull request: the first keeps the ID, the others take the next free IDs. This is the only case where a task is rewritten.
   - When a pull request needs an entry and has no changelog task, add one with the next free ID, following the project's changelog rules.
7. **A check of the whole feature goes where the feature is complete.** A task that verifies the whole behavior, such as a full regression run, a walk through `quickstart.md` or a performance measurement, goes in the pull request that completes that behavior.

Do not split a pull request only to make it smaller when its parts cannot be reviewed or merged separately.

### 3. Write the delivery plan

**In `tasks.md`**, replace the phases with one phase per pull request, in the order of implementation. The pull requests of one stack follow each other, from the bottom to the top. Number the phases from 1, and letter the pull requests `A`, `B`, `C` in the same order. Each phase has this form:

```markdown
## Phase 2: PR B — Branch cleanup

**Branch**: `ifc-2167-placeholder-automations-b-branch-cleanup`
**Base**: PR A
**Changelog**: none — nothing that a user can notice
**Estimated size**: about 120 changed lines

Removes the records of a branch when the branch is deleted. Includes the test of a deletion that is resumed.

- [ ] T030 [P] [US4] Write ...
- [ ] T032 [US4] In ...
```

- **Heading:** `## Phase <number>: PR <letter> — <title>`. The title names what the pull request delivers. It becomes the title of the pull request and of its Jira issue.
- **Branch:** the name of the current branch (`git branch --show-current`), then `-<letter>-<short title>`, in lowercase with hyphens.
- **Base:** `trunk`, or `PR <letter>` for a phase above this one. The trunk is the branch that holds the spec documents when the implementation starts: the feature branch, or the branch that it was merged into.
- **Changelog:** `none — <why no user can notice the change>`, or `required — <the change that a user can notice>`.
- **Estimated size:** the changed lines of this pull request, tests included.
- Then one or two sentences that say what the pull request delivers and what it leaves to another one, then its tasks.

Use the heading `## Phase` only for a pull request. Rewrite the other sections of `tasks.md` that name the old phases, such as the dependencies and the order of execution, so that they describe the new phases.

**In `plan.md`**, add a `## Delivery` section, or replace the one that exists:

```markdown
## Delivery

| PR | Phase | Branch | Base | Estimated size | Changelog | Delivers |
|---|---|---|---|---|---|---|
| A | 1 | `...-a-fingerprint-storage` | trunk | about 400 lines | none | The record model, its queries and its repository |
```

Below the table, name the pull request after which the behavior of the product changes, and say in one or two sentences why the pull requests below it must merge first. When the feature is one pull request, write one line in place of the table: the estimated size, and that the feature is delivered on the feature branch.

Then check the plan, and correct `tasks.md` until the check prints `ok`:

```bash
python3 .specify/extensions/opsmill/scripts/python/delivery.py check <feature directory>/tasks.md
```

The workflow runs the same check after this phase, and also stops when a task of the earlier `tasks.md` is missing.

### 4. Report the delivery plan

Print the table of the `## Delivery` section, or its one line.

**Verdict line (REQUIRED).** The **final line** of your output MUST be exactly, unwrapped:

`DELIVERY: <SINGLE|STACKED> | PRS: <number of pull requests> | STACKS: <number of stacks>`

- `DELIVERY: SINGLE` — one pull request on the feature branch. `PRS` and `STACKS` are `1`, and `tasks.md` declares no `**Branch**` line.
- `DELIVERY: STACKED` — several pull requests, each with its phase in `tasks.md`.

The workflow reads this line. Write the words `DELIVERY: SINGLE` and `DELIVERY: STACKED` nowhere else in your output.
