---
description: Open or update the pull requests of a feature that tasks.md splits into stacks — one pull request per phase — with gh stack.
---

## User Input

```text
$ARGUMENTS
```

You **MUST** consider the user input before proceeding (if not empty). The user input is optional. It may name the spec directory (for example `specs/008-foo`), and it may ask for pull requests that are ready for review instead of drafts.

## Outline

`speckit.opsmill.prep` splits a large feature into pull requests, one phase of `tasks.md` each, and `speckit.opsmill.implement` builds each one on its own local branch, in stacks that `gh stack` tracks. This command publishes a stack: it pushes its branches and opens or updates its pull requests on GitHub.

The user asks for that by running this command, so push and open the pull requests without asking again. Do nothing else on GitHub: do not merge, do not comment, and do not mark a pull request ready for review unless the user input asks for it.

If `gh stack` refuses a command, quote its message and stop. Do not get the same result another way, for example with `git push --force` or `gh pr create`.

### 1. Read the delivery plan

Resolve the spec directory: the one that the user input names, otherwise the most recently modified directory under `specs/` that has a `tasks.md`. Then run from the repository root:

```bash
python3 .specify/extensions/opsmill/scripts/python/delivery.py status <spec directory>
```

- **`one pull request on the current branch`**: the feature is not split, and this command does not apply. Tell the user to open the pull request of the current branch with the project's own flow, and stop.
- **A `BLOCKED:` line**: quote it and stop.
- **Otherwise** the output lists each stack, and for each of its pull requests the phase heading, the branch and whether it is created, the base, the changelog decision and the number of open tasks.

### 2. Check what can be published

1. `gh stack --version` must succeed. If it does not, tell the user to run `gh extension install github/gh-stack`, and stop.
2. `git status --porcelain` must print nothing. If it prints something, tell the user to commit or remove the changes, and stop.
3. A stack is published up to its highest created branch. Leave out a stack that has no created branch, and say that `speckit.opsmill.implement` has to build it first.
4. When a created branch has open tasks, name it and ask the user whether to open its pull request as a draft anyway or to leave its stack for later. A branch above an unfinished one is not created, so the question concerns the top of a stack.

### 3. Publish each stack

For each stack to publish, from the first one:

1. Check out its highest created branch, and read the stack: `gh stack view --json`. Its `trunk` is the branch that the bottom pull request targets.
2. The trunk must exist on the remote: `git ls-remote --exit-code --heads origin <trunk>`. When it does not, it is the feature branch that holds the spec documents and that was never pushed: tell the user, then push it with `git push -u origin <trunk>`. The pull request of that branch is not part of the stack. When it has none, tell the user to open it with the project's own flow: until it is merged, the bottom pull request of the stack targets that branch.
3. Push the branches and open the pull requests: `gh stack submit --auto`. It opens the new pull requests as drafts, with generated titles, and sets the base of each one to the branch below it. Add `--open` only when the user input asks for pull requests that are ready for review.
4. Give each pull request of the stack its title and its description. Read the number and the URL with `gh pr view <branch> --json number,url`, write the description to a file outside the repository, then run `gh pr edit <number> --title <title> --body-file <file>`.
   - Follow the project's rules for pull request titles and descriptions when it has some, in `AGENTS.md` or in the guideline that it names. They take precedence over the form below.
   - Otherwise the title is the title of the phase, without `PR <letter> —`. The description holds, in this order:
     - what the pull request delivers, from the sentences of its phase in `tasks.md`;
     - its place in the stack, for example "2 of 6, based on #123", and what the pull requests above it add;
     - the task IDs that it implements;
     - how it was tested, from the rows of its tests in the implementation report (`opsmill-implement-report.md`, or the report file of its stack);
     - its `**Changelog**` line.
   - State only what the diff of that pull request holds. Do not describe the whole feature in each pull request.

### 4. Report

Print one table: stack, phase heading, branch, pull request URL, and draft or ready for review.

Then tell the user the commands that keep a stack in order:

- `gh stack view` shows the stack and the state of its pull requests.
- To change a pull request after a review: check out its branch, commit the change, then run `gh stack rebase --upstack` to replay the branches above it, and `gh stack push`.
- After a pull request of the stack is merged: `gh stack sync`.
- `/speckit.taskstoissues` creates one Jira issue per pull request, in a repository that installed `opsmill-jira`.

When `tasks.md` has a stack that is not built yet, say that `speckit.opsmill.implement` builds the next one.
