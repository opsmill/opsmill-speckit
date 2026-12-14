# Changelog

One entry per release of opsmill-speckit, tagged `vX.Y.Z`. Each entry starts
with a table of every bundle and component and the version that the release
holds, then has one section per bundle or component that changed.

Each bundle and component has its own version, in its manifest
(`bundle.yml`, `extension.yml`, `preset.yml`), and follows
[Semantic Versioning](https://semver.org/spec/v2.0.0.html). The format of
each section follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

Before 1.5.0 there were no bundles: each tag released the extension at the
tag's version, and the presets shared one collection version, 1.0.0 in
`v1.1.0`, 1.1.0 in `v1.2.0` and 1.2.0 in `v1.4.0`.

## [1.6.0] - Unreleased

A feature reaches review as a stack of small pull requests: `tasks.md` holds
one phase per pull request, `opsmill-implement` puts each phase on its own
branch with `gh stack`, and a tracking page draws the stack.

| Bundle or component | Kind | Version | Source |
|---|---|---|---|
| `opsmill-sdd` | bundle | 1.1.0 | opsmill-speckit |
| `opsmill-jira` | bundle, includes `opsmill-sdd` | 1.1.0 | opsmill-speckit |
| `opsmill` | extension | 1.6.0 | opsmill-speckit |
| `critique-opsmill` | preset | 1.5.1 | opsmill-speckit |
| `jira-branch` | preset | 1.5.1 | opsmill-speckit |
| `reconcile-opsmill` | preset | 1.5.1 | opsmill-speckit |
| `taskstoissues-jira` | preset | 1.6.0 | opsmill-speckit |
| `opsmill-prep` | workflow, in `opsmill-sdd` | 1.1.0 | opsmill-speckit |
| `opsmill-implement` | workflow, in `opsmill-sdd` | 1.1.0 | opsmill-speckit |
| `opsmill-auto` | workflow, in `opsmill-sdd` | 1.1.0 | opsmill-speckit |
| `checkpoint` | extension | 1.0.0 | [aaronrsun/spec-kit-checkpoint](https://github.com/aaronrsun/spec-kit-checkpoint/releases/tag/v1.0.0) |
| `critique` | extension | 1.0.0 | [arunt14/spec-kit-critique](https://github.com/arunt14/spec-kit-critique/releases/tag/v1.0.0) |
| `reconcile` | extension | 1.3.1 | [stn1slv/spec-kit-reconcile](https://github.com/stn1slv/spec-kit-reconcile/releases/tag/v1.3.1) |
| `git` | extension, in `opsmill-jira` | 1.0.1 | ships with Spec Kit |

### opsmill-prep 1.1.0

#### Changed
- The tasks phase groups `tasks.md` into one phase per pull request, with the
  heading `## Phase <N>: PR <letter> — <title>`. Each phase has a `**Base:**`
  line (the trunk, or the letter of the pull request it stacks on), an
  `**Estimate:**` line, a scope paragraph and its tasks.
- The tasks phase keeps each pull request under about 400 changed lines,
  tests included, and starts a pull request that depends on no other from the
  trunk. It adds a changelog task only to the pull requests whose change a
  user can notice, and leaves no pull request that breaks the product before a
  later one lands.

### opsmill-implement 1.1.0

#### Added
- A `tasks.md` with pull request phases is implemented one phase per branch,
  managed with `gh stack`: `gh stack init --base <feature branch> <branch>`
  for the first pull request of a stack or an isolated one, `gh stack add
  <branch>` for the next one. Each phase gets its own chunks, one review of
  its diff and its own report. The run never pushes.
- The `phase` input limits the run to one pull request phase, for example
  `A`. Without it, the run implements the phases that have open tasks one after
  the other, and stops after a phase whose report is not `DONE`.

#### Changed
- The run stops with a `BLOCKED:` line when `tasks.md` has pull request phases
  and `gh stack` is not installed, mixes pull request phases with other
  phases, or stacks a pull request on a later one. It also stops when the
  `phase` input names no phase, or when a pull request stacks on one that is
  not implemented yet.

### opsmill-auto 1.1.0

#### Added
- The `phase` input, which the run passes to `opsmill-implement`.

### opsmill 1.6.0

#### Added
- `scripts/python/pr_stack.py` puts each pull request phase on its branch,
  counts the open tasks of a phase, lists the pull requests of a feature, and
  writes the tracking page.
- `/speckit.opsmill.implement` and `/speckit.opsmill.auto` show a tracking
  page of the stack: the trunk, the feature branch, and each pull request as a
  block on its base, with its branch, Jira key, tasks, changed lines against
  the estimate, and state. In Claude Code they publish it as an Artifact,
  updated at the same URL after each phase; with another agent they give the
  path of the file. The page never stops a run.

#### Changed
- `/speckit.opsmill.implement` takes a pull request phase in its input, for
  example `PR B`.
- The chunk phase implements the tasks of one pull request phase, on the
  branch that the workflow checked out, and runs no `gh stack` command.
- The report phase covers one pull request phase. Its last section lists the
  pull requests of the feature in stack order, with their branch, base,
  changed lines, estimate and changelog task, and tells the user to publish
  them with `gh stack submit` and `gh stack sync`.
- The summary of `/speckit.opsmill.prep` lists the pull request phases of
  `tasks.md`.

### taskstoissues-jira 1.6.0

#### Changed
- When the Epic already has child issues, the command matches them to the
  phases of `tasks.md` and updates their summary and description, instead of
  creating duplicates. It creates only the missing issues. A phase matches the
  key given for it in the arguments (`A=IFC-2168`), the key of its
  `**Jira:**` line, or the child issue whose summary starts with
  `PR <letter>`.
- An issue of a pull request phase has the summary `PR <letter> — <title>`,
  and a description with its base, its estimate, its scope and its open tasks
  as a Jira task list.
- The `Blocks` links follow the stack, from the `**Base:**` lines, in addition
  to the `T<NNN>` mentions. A link that exists already is not created again.

### opsmill-sdd 1.1.0, opsmill-jira 1.1.0

#### Changed
- `opsmill-sdd` pins `opsmill` 1.6.0, and `opsmill-prep`,
  `opsmill-implement` and `opsmill-auto` 1.1.0. `opsmill-jira` pins
  `opsmill-sdd` 1.1.0 and `taskstoissues-jira` 1.6.0.

## [1.5.2] - 2026-12-14

Fixes of the workflows, the commands and the presets, found in review of the
upgrade of five OpsMill repositories to 1.5.1. The `opsmill` extension, the
three workflows and both bundles now require Spec Kit 1.2.6 or later.

| Bundle or component | Kind | Version | Source |
|---|---|---|---|
| `opsmill-sdd` | bundle | 1.0.2 | opsmill-speckit |
| `opsmill-jira` | bundle, includes `opsmill-sdd` | 1.0.2 | opsmill-speckit |
| `opsmill` | extension | 1.5.2 | opsmill-speckit |
| `critique-opsmill` | preset | 1.5.1 | opsmill-speckit |
| `jira-branch` | preset | 1.5.1 | opsmill-speckit |
| `reconcile-opsmill` | preset | 1.5.1 | opsmill-speckit |
| `taskstoissues-jira` | preset | 1.5.1 | opsmill-speckit |
| `opsmill-prep` | workflow, in `opsmill-sdd` | 1.0.2 | opsmill-speckit |
| `opsmill-implement` | workflow, in `opsmill-sdd` | 1.0.2 | opsmill-speckit |
| `opsmill-auto` | workflow, in `opsmill-sdd` | 1.0.1 | opsmill-speckit |
| `checkpoint` | extension | 1.0.0 | [aaronrsun/spec-kit-checkpoint](https://github.com/aaronrsun/spec-kit-checkpoint/releases/tag/v1.0.0) |
| `critique` | extension | 1.0.0 | [arunt14/spec-kit-critique](https://github.com/arunt14/spec-kit-critique/releases/tag/v1.0.0) |
| `reconcile` | extension | 1.3.1 | [stn1slv/spec-kit-reconcile](https://github.com/stn1slv/spec-kit-reconcile/releases/tag/v1.3.1) |
| `git` | extension, in `opsmill-jira` | 1.0.1 | ships with Spec Kit |

### opsmill-prep 1.0.2

#### Fixed
- Changes that were in the working tree before a run ended up in the commit
  of the specify phase. The workflow now stops before the first phase, with a
  `BLOCKED:` reason, when the working tree has uncommitted changes.
- When the alignment check could not read the PRD that the request points
  to, it gave the verdict `SKIPPED`, and the implementation ran on a spec that
  was never checked. The check now reports `UNREACHABLE`, and the workflow
  stops with a `BLOCKED:` reason.
- A critique or an alignment phase that printed no verdict line let the spec
  pass as ready. The workflow now stops with a `BLOCKED:` reason.

#### Changed
- Requires Spec Kit 1.2.6 or later.

### opsmill-implement 1.0.2

#### Fixed
- A report that quoted `STATUS: DONE | SPEC_DIR:` before an `INCOMPLETE`
  status line ended the run as completed. Only the last line of the report
  counts now.
- A report that ended with `STATUS: DONE` while `tasks.md` still had unticked
  tasks ended the run as completed. The run now ends with `INCOMPLETE:`.
- The spec directory was written into the source of the shell steps, so a
  quote in the value ran as a shell command. It is passed through the
  environment.
- When the base commit recorded in the ledger was no longer an ancestor of
  `HEAD`, for example after a rebase, the ledger kept the old one. It records
  the new base commit.

#### Changed
- Requires Spec Kit 1.2.6 or later, for the `env` of shell steps.

### opsmill-auto 1.0.1

#### Fixed
- The spec directory is passed from `opsmill-prep` to `opsmill-implement`
  directly, and a branch that no run could reach is removed.

#### Changed
- Requires Spec Kit 1.2.6 or later, as `opsmill-implement` does.

### opsmill 1.5.2

#### Fixed
- `/speckit.opsmill.auto` picked up the last incomplete run whatever the user
  input, so a new request restarted the implementation of an earlier feature.
  It picks up a run only when the input is empty or names its feature
  directory, and only a run that ended `INCOMPLETE`.
- The review phase checked for a clean tree with `git status`, which prints a
  message on a clean tree too, so `code-simplifier` never ran. It uses
  `git status --porcelain`, lets `code-simplifier` edit the files, discards
  its staged changes and new folders, and records in the ledger whether the
  pass ran.
- The review phase did not run the tests again after its fixes. It does, and
  the implementation report includes the tests that the fixes changed and the
  lint and format status of each chunk.
- `/speckit.opsmill.implement` copied the step name of the result into its
  final status line, and read a report that does not exist when the run
  stopped before the report phase.
- The alignment check reports `UNREACHABLE` when it cannot read the PRD, and
  writes PRD links without credentials or signed parameters.
- The realign phase fetches the linked PRD again, so it can restore the
  requirements of a request that is a URL. When the fetch fails, it works from
  the findings of the alignment check alone.
- The critique phase writes a report in `critiques/` in fallback mode too.
- The chunk phase marks a modified test that it could not run as `MISSING`,
  skips the tasks that an earlier chunk recorded as blocked, and leaves the
  approval of live-stack commands to the permission settings.
- prep, implement and auto report the plan phase that follows a remediation
  pass, tell the user when the watch of a run restarts, quote the error of a
  failed phase from the output of the run, and list every `BLOCKED:` and
  `INCOMPLETE:` cause of the workflows.
- prep says that `READY` does not mean that a critique or an alignment check
  ran, and implement and auto describe a completed run with its deferred E2E
  tests and the coverage of its gates.
- The install hint names `opsmill-jira` next to `opsmill-sdd`, and the
  commands name every Claude Code settings file that allows the tools of the
  phases.
- In a session that ends when the agent stops, such as `claude -p`, prep,
  implement and auto wait in the foreground until the run ends, and they keep
  the output of the run out of the repository.
- extract routes error-handling conventions to `exceptions.md` when the repo
  has one.
- The workflow result lists the verdicts of nested phases in run order, with
  every pass, so the coverage line takes the mode of the last critique.
- The workflow result quotes the end of the output of a phase that printed no
  verdict line, and keeps the whole stop line when it quotes an input.

#### Changed
- Requires Spec Kit 1.2.6 or later.

### reconcile-opsmill 1.5.1

#### Changed
- `/speckit.reconcile.run` takes the feature directory as its first argument,
  like the reconcile extension and its hook prompt, then the scope flags, then
  the gap report. It no longer reconciles the active feature by default.

#### Fixed
- The command edited the artifacts without approval. It asks the team to
  approve each drift item and each constitution conflict, and writes only the
  approved items.
- `tasks.md` is created only when a remediation task is written. Under a
  scope that excludes `tasks.md`, the integration test is reported instead.
- A re-run on the same gap report duplicated its tasks and revision notes. It
  updates the ones it wrote before, under one `## Revisions` heading.
- Task IDs continue with the width the file uses, such as `T1000`.
- Spec edits target the sections of the Spec Kit spec template.
- Follow-up commands are named in the agent's own syntax, and the command no
  longer suggests a phase-scoped `/speckit.taskstoissues` run.
- The README lists how the preset differs from the extension's command.

### jira-branch 1.5.1

#### Fixed
- Without git, the command still reports `BRANCH_NAME` and `FEATURE_NUM`.
- The command describes the options of the git extension branch script
  correctly.

### taskstoissues-jira 1.5.1

#### Fixed
- The Epic and Team custom fields were nested under `custom_fields`, so Jira
  ignored them. They are set directly in `additional_fields`.
- Dependency link calls pass the cloud ID, and a failed link stops the run
  and prints the issues to delete.
- The nested keys of `dev/jira.yml` are checked before any Atlassian call, and
  the `cloud` URL matches the site with or without a trailing slash.
- The team lookup searches every page of issues instead of the 20 most
  recent.
- Each task keeps its indented continuation lines in the Jira description.
- An unreadable `.specify/extensions.yml` is reported instead of skipping its
  hooks silently, and mandatory hooks are run, not only printed.
- The README says that a phase with no unchecked task gets no Jira issue.
- The command names the Atlassian tools and parameters as the current
  Atlassian MCP server does: `issueType`, `assignee` and `labels` beside
  `additional_fields`, `accountId`, the `pageInfo` paging fields, and the
  `createJiraIssueLink` operation through `executeWrite`, whatever the prefix
  of the server's tools.

### critique-opsmill, jira-branch, reconcile-opsmill, taskstoissues-jira 1.5.1

#### Fixed
- The link to the install section of the repo README was relative, and did
  not resolve once the preset was installed in a project.

### opsmill-sdd 1.0.2, opsmill-jira 1.0.2

#### Changed
- `opsmill-sdd` pins `opsmill` 1.5.2, `critique-opsmill` and
  `reconcile-opsmill` 1.5.1, `opsmill-prep` and `opsmill-implement` 1.0.2,
  and `opsmill-auto` 1.0.1. `opsmill-jira` pins `opsmill-sdd` 1.0.2,
  `jira-branch` and `taskstoissues-jira` 1.5.1.
- Both require Spec Kit 1.2.6 or later.

## [1.5.1] - 2026-11-27

The workflows commit in a repo that ignores `.specify/workflows/runs/`, and
rely on that `.gitignore` line alone to leave the run state out. README:
[Ignore the run state of the workflows](README.md#3-ignore-the-run-state-of-the-workflows).

| Bundle or component | Kind | Version | Source |
|---|---|---|---|
| `opsmill-sdd` | bundle | 1.0.1 | opsmill-speckit |
| `opsmill-jira` | bundle, includes `opsmill-sdd` | 1.0.1 | opsmill-speckit |
| `opsmill` | extension | 1.5.1 | opsmill-speckit |
| `critique-opsmill` | preset | 1.5.0 | opsmill-speckit |
| `jira-branch` | preset | 1.5.0 | opsmill-speckit |
| `reconcile-opsmill` | preset | 1.5.0 | opsmill-speckit |
| `taskstoissues-jira` | preset | 1.5.0 | opsmill-speckit |
| `opsmill-prep` | workflow, in `opsmill-sdd` | 1.0.1 | opsmill-speckit |
| `opsmill-implement` | workflow, in `opsmill-sdd` | 1.0.1 | opsmill-speckit |
| `opsmill-auto` | workflow, in `opsmill-sdd` | 1.0.0 | opsmill-speckit |
| `checkpoint` | extension | 1.0.0 | [aaronrsun/spec-kit-checkpoint](https://github.com/aaronrsun/spec-kit-checkpoint/releases/tag/v1.0.0) |
| `critique` | extension | 1.0.0 | [arunt14/spec-kit-critique](https://github.com/arunt14/spec-kit-critique/releases/tag/v1.0.0) |
| `reconcile` | extension | 1.3.1 | [stn1slv/spec-kit-reconcile](https://github.com/stn1slv/spec-kit-reconcile/releases/tag/v1.3.1) |
| `git` | extension, in `opsmill-jira` | 1.0.1 | ships with Spec Kit |

### opsmill-prep 1.0.1, opsmill-implement 1.0.1

#### Fixed
- In a repo that ignores `.specify/workflows/runs/`, as the README asks,
  every commit step exited with an error: `git add` refuses a pathspec that
  names an ignored folder, and the steps excluded that folder by name. The
  first commit step stopped the run after the specify phase. The steps now
  run `git add -A`.

#### Changed
- Each workflow starts with a step that stops the run with a `BLOCKED:`
  reason when the repo's `.gitignore` does not ignore
  `.specify/workflows/runs/`. Without that line, `git add -A` would commit the
  run state, which holds absolute paths of the machine.

### opsmill 1.5.1

#### Changed
- The review phase of `opsmill-implement` runs `git status` without excluding
  the run folder, which the `.gitignore` of the repo now leaves out.

### opsmill-sdd 1.0.1, opsmill-jira 1.0.1

#### Changed
- `opsmill-sdd` pins `opsmill` 1.5.1, `opsmill-prep` 1.0.1 and
  `opsmill-implement` 1.0.1. `opsmill-jira` pins `opsmill-sdd` 1.0.1.

## [1.5.0] - 2026-11-26

Repos install opsmill-speckit through two bundles, from the opsmill catalogs.
Every opsmill-speckit bundle and component requires Spec Kit 1.2.4 or later. README:
[Install](README.md#install) and [Upgrading from 1.4.1 or earlier](README.md#upgrading-from-141-or-earlier).

| Bundle or component | Kind | Version | Source |
|---|---|---|---|
| `opsmill-sdd` | bundle | 1.0.0 | opsmill-speckit |
| `opsmill-jira` | bundle, includes `opsmill-sdd` | 1.0.0 | opsmill-speckit |
| `opsmill` | extension | 1.5.0 | opsmill-speckit |
| `critique-opsmill` | preset | 1.5.0 | opsmill-speckit |
| `jira-branch` | preset | 1.5.0 | opsmill-speckit |
| `reconcile-opsmill` | preset | 1.5.0 | opsmill-speckit |
| `taskstoissues-jira` | preset | 1.5.0 | opsmill-speckit |
| `opsmill-prep` | workflow, in `opsmill-sdd` | 1.0.0 | opsmill-speckit |
| `opsmill-implement` | workflow, in `opsmill-sdd` | 1.0.0 | opsmill-speckit |
| `opsmill-auto` | workflow, in `opsmill-sdd` | 1.0.0 | opsmill-speckit |
| `checkpoint` | extension | 1.0.0 | [aaronrsun/spec-kit-checkpoint](https://github.com/aaronrsun/spec-kit-checkpoint/releases/tag/v1.0.0) |
| `critique` | extension | 1.0.0 | [arunt14/spec-kit-critique](https://github.com/arunt14/spec-kit-critique/releases/tag/v1.0.0) |
| `reconcile` | extension | 1.3.1 | [stn1slv/spec-kit-reconcile](https://github.com/stn1slv/spec-kit-reconcile/releases/tag/v1.3.1) |
| `git` | extension, in `opsmill-jira` | 1.0.1 | ships with Spec Kit |

### opsmill-sdd 1.0.0

#### Added
- First version, for every repo: the `opsmill` extension, `checkpoint`,
  `critique` with `critique-opsmill`, `reconcile` with `reconcile-opsmill`,
  and the workflows `opsmill-prep`, `opsmill-implement` and `opsmill-auto`.

### opsmill-jira 1.0.0

#### Added
- First version, for repos that track their work in Jira: `opsmill-sdd`, plus
  `jira-branch`, `taskstoissues-jira`, and the `git` extension whose
  `before_specify` hook runs the command that `jira-branch` replaces. Spec Kit
  1.2.4 no longer installs `git` on `specify init`.
- Spec Kit installs a newer patch release of `git` that it ships in place of
  the pinned 1.0.1, with a warning. A Spec Kit release that ships `git` 1.1 or
  later needs a new version of this bundle.

### opsmill-prep 1.0.0

#### Added
- Spec Kit workflow that prepares a feature in one step per phase: specify,
  plan, critique, tasks, then a check of the spec against the request. The
  workflow commits after each phase.
- The workflow repeats plan and critique while the critique verdict is
  `RETHINK`, three passes at most. It repeats the whole pass while the check
  finds significant drift, with two remediation passes at most. At a limit,
  the run stops with an error. See [Workflows](README.md#workflows).
- When the specify, plan or tasks phase writes no `spec.md`, `plan.md` or
  `tasks.md` during the run, for example because Claude Code refused it a
  tool, the run stops at that phase with a `BLOCKED:` reason. The check
  compares the file with the commit just before the phase, so neither the files
  of an earlier feature, which `.specify/feature.json` can still point to, nor
  the files of an earlier pass of the same run pass it. In a remediation pass,
  the plan phase updates `plan.md` for the corrected spec and names the spec
  corrections it follows.
- The commit steps leave out `.specify/workflows/runs/`, so the run state,
  which holds local absolute paths, does not end up in the feature branch.

### opsmill-implement 1.0.0

#### Added
- Spec Kit workflow that implements a spec directory in one step per phase:
  one step per chunk of `tasks.md`, each in its own agent process, then one
  review and one report.
- The workflow stops before the first chunk when `spec.md`, `plan.md` or
  `tasks.md` is missing, or when the working tree has uncommitted changes.
- It repeats the chunk step while `tasks.md` has unticked tasks and the last
  chunk ticked at least one, with twenty chunks at most. It ends with an error
  unless the report ends with `STATUS: DONE`. See
  [Workflows](README.md#workflows).
- The commit steps leave out `.specify/workflows/runs/`, like the check
  before the first chunk.

### opsmill-auto 1.0.0

#### Added
- Spec Kit workflow that runs `opsmill-prep`, then `opsmill-implement` on the
  new spec when `opsmill-prep` completed. See
  [Workflows](README.md#workflows).

### opsmill 1.5.0

#### Added
- `speckit.opsmill.prep-critique`, `speckit.opsmill.prep-align` and
  `speckit.opsmill.prep-realign`: the phases of the `opsmill-prep` workflow
  that Spec Kit has no command for. The workflow runs them.
- `speckit.opsmill.implement-chunk`, `speckit.opsmill.implement-review` and
  `speckit.opsmill.implement-report`: the phases of the `opsmill-implement`
  workflow. The review phase runs `/code-review` at the `medium` effort level
  when the `pr-review-toolkit` plugin is not installed.
- The tasks phase of `opsmill-prep` creates no task that pushes the branch or
  opens, edits or comments on a pull request, and the chunk phase never does
  any of these.
- The chunk phase may build images and start Docker stacks for a task that
  needs a running application, then removes them. Without this, a phase
  judged these actions to need an approval and left those tasks blocked.
- `speckit.opsmill.auto` picks up a run that ended `INCOMPLETE`: when the
  feature directory holds `spec.md`, `plan.md` and `tasks.md`, it starts
  `opsmill-implement` on that directory instead of a new `opsmill-auto` run.
  `specify workflow resume` restarts at the final check and runs no chunk.
- `opsmill-implement` keeps its ledger until a run ends `DONE`, and records
  in it the commit that the run started from. A run that picks up an
  unfinished one starts from that commit, so its review covers the work of
  both runs and its report lists the chunks of both.
- `scripts/python/workflow_result.py`: prints the result of a workflow run,
  with one `coverage:` line for the critique and for the review. A line that
  does not say `full` reports a critique or a review of reduced coverage, with
  the command that installs the full one. It also reads the verdicts of a
  nested workflow that failed, such as the `STATUS:` line of `opsmill-implement`
  in a failed `opsmill-auto` run. `prep`, `implement` and `auto` read the
  result with it.

#### Changed
- `speckit.opsmill.prep` starts the `opsmill-prep` workflow, tells which phase
  starts and reports the result of the run. It no longer runs the phases
  itself: the workflow file states their order and their limits. Its final
  `STATUS:` line keeps the same format.
- `speckit.opsmill.implement` and `speckit.opsmill.auto` start the
  `opsmill-implement` and `opsmill-auto` workflows in the same way. The final
  `STATUS:` line of `implement` keeps the same format.
- `implement` implements each chunk in its own agent process instead of a
  subagent, and no longer pauses for the user: it ends with `STATUS: BLOCKED`
  when the spec directory is not ready or the working tree has uncommitted
  changes.
- `implement` stops implementing when a chunk completes no task, instead of
  moving on to the next chunk. The review and the report still run.
- Requires Spec Kit 1.2.4 or later, instead of 0.8.0.
- Installed through the bundles, from the zip `opsmill-1.5.0.zip` of the
  GitHub Release, instead of the archive of a tag.
- `.extensionignore` also leaves out `bundles/`, `catalog/`, `README.md` and
  `CHANGELOG.md`, so a change to the repo documentation does not change the
  extension.

### critique-opsmill 1.5.0

#### Changed
- Requires Spec Kit 1.2.4 or later, instead of 0.8.0.
- Installed through the bundles, from its own zip in the catalog.

### jira-branch 1.5.0

#### Changed
- Requires Spec Kit 1.2.4 or later, instead of 0.8.0.
- Installed through `opsmill-jira`, from its own zip in the catalog.

### reconcile-opsmill 1.5.0

#### Changed
- Requires Spec Kit 1.2.4 or later, instead of 0.8.0.
- Installed through the bundles, from its own zip in the catalog.
- The bundles pin `reconcile` 1.3.1 instead of commit `886f1dd`, which the
  README of 1.4.1 and earlier installed. On Spec Kit 1.2.4, the install check in CI installs
  `reconcile` 1.3.1 and checks that this preset replaces its
  `speckit.reconcile.run`. Whether the upstream
  changes since `886f1dd` belong in the preset's text is not checked yet.

### taskstoissues-jira 1.5.0

#### Changed
- Requires Spec Kit 1.2.4 or later, instead of 0.8.0.
- Installed through `opsmill-jira`, from its own zip in the catalog.

## [1.4.1] - 2026-11-06

| Component | Kind | Version |
|---|---|---|
| `opsmill` | extension | 1.4.1 |
| `critique-opsmill` | preset | 1.0.0 |
| `jira-branch` | preset | 1.0.0 |
| `reconcile-opsmill` | preset | 1.1.0 |
| `taskstoissues-jira` | preset | 1.0.0 |

### opsmill 1.4.1

The extension ships the agent hooks that point spec-kit's scripts at the
project's Python environment, which provides PyYAML. A repo no longer copies
them. README: [Agent hooks for PyYAML](https://github.com/opsmill/opsmill-speckit/blob/v1.4.1/README.md#agent-hooks-for-pyyaml).

#### Added
- `scripts/bash/python-env.sh`: a Claude Code session start hook that sets
  `SPECKIT_PYTHON_EXECUTABLE` and `SPECKIT_PYTHON` to the project's Python
  environment when it can import PyYAML.
- `scripts/bash/route-codex.sh` and `scripts/python/route_codex.py`: a Codex
  hook that runs `setup-plan.sh`, `setup-tasks.sh`, `resolve-template.sh` and
  spec-kit's own `create-new-feature.sh` through `scripts/bash/python-run.sh`,
  which sets the same variables. The copies in opsmill/infrahub#11376
  rerouted only the first two: `/speckit-constitution` runs
  `resolve-template.sh`, and agents fall back to `create-new-feature.sh` when
  the git extension cannot create the branch.
  The hook rewrites only a command that is exactly one call of these
  scripts in the current repository, because Codex runs a rewritten command
  without asking for approval.
- Both hooks use the main checkout's environment in a linked git worktree
  that has none of its own.
- CI: the install check runs both hooks in the installed project, and unit
  tests cover the Codex hook's command matching.

#### Changed
- `extension.version` bumped `1.4.0` → `1.4.1`.
- README: step 6 of the spec-kit 1.2 upgrade adds the hooks to the repo.

## [1.4.0] - 2026-10-27

| Component | Kind | Version |
|---|---|---|
| `opsmill` | extension | 1.4.0 |
| `critique-opsmill` | preset | 1.0.0 |
| `jira-branch` | preset | 1.0.0 |
| `reconcile-opsmill` | preset | 1.1.0 |
| `taskstoissues-jira` | preset | 1.0.0 |

### opsmill 1.4.0

The current workflow runs on spec-kit 1.2, and still on 0.8.0 and later.
README: [Upgrading spec-kit to 1.2 or later](https://github.com/opsmill/opsmill-speckit/blob/v1.4.0/README.md#upgrading-spec-kit-to-12-or-later).

#### Changed
- `extension.version` bumped `1.3.2` → `1.4.0`.
- `implement` reviews with the `pr-review-toolkit` Claude Code plugin when it is
  installed, else with `/code-review`, else with its built-in
  reviewer. The spec-kit `review` extension is no longer used: it does not
  install on spec-kit 1.x. The `REVIEW:` field of the status line now reads
  `plugin`, `command`, `fallback`, `none` or `n/a`, instead of `extension`,
  `fallback`, `none` or `n/a`. Shipped as a minor bump, as in 1.3.0, whose
  consumer audit found `auto` (updated here) to be the only reader of it.
- README: the `checkpoint` extension, which provides the
  `speckit-checkpoint-commit` skill that `prep`, `implement` and `auto` commit
  with, is listed with the other companions.
- `.extensionignore` also excludes `.github/` and `.git`, so the repo's CI files
  and, for a `--dev` install from a clone, its git history are not copied into
  `.specify/extensions/opsmill/`.

#### Fixed
- `summary` and `qa` find `check-prerequisites.sh` again on Spec Kit 1.2, which
  resolves a command's script path from the extension directory.

### critique-opsmill 1.0.0

#### Added
- **`critique-opsmill`** (`1.0.0`) — overrides `speckit.critique.run` from
  the spec-kit-critique extension, whose command cannot find its script on
  spec-kit 1.2. Upstream `run.md` at `v1.0.0`, with `../../scripts/` paths
  and the path where the extension installs its report template.

### jira-branch 1.0.0

#### Added
- **`jira-branch`** (`1.0.0`) — overrides `speckit.git.feature` so that a
  feature branch needs a JPD or Jira reference. Replaces the `infrahub` preset
  of opsmill/infrahub, which breaks on spec-kit 1.2: the git extension renamed
  its branch script, and `FEATURE_NUM` holds the full branch name. It creates
  the branch with `git checkout -b`, a command that permission rules can match.

## [1.3.2] - 2026-10-23

| Component | Kind | Version |
|---|---|---|
| `opsmill` | extension | 1.3.2 |
| `reconcile-opsmill` | preset | 1.1.0 |
| `taskstoissues-jira` | preset | 1.0.0 |

### opsmill 1.3.2

#### Added
- `.extensionignore` excludes `presets/` from the installed extension. A tag
  archive holds the whole repo, so `specify extension add` copied the presets
  into `.specify/extensions/opsmill/`, where spec-kit never reads them.

#### Fixed
- README: installs pin a release tag instead of `main`. The preset installs
  used `specify preset add --from … --subdir`, an option no spec-kit release
  has; they now install with `--dev` from a clone of the tag.
- README: the `critique` and `review` companion extensions move from Requires
  to an optional section, since `prep`, `auto`, and `implement` fall back to a
  built-in pass without them.

#### Changed
- `extension.version` bumped `1.3.1` → `1.3.2`.

## [1.3.1] - 2026-10-23

| Component | Kind | Version |
|---|---|---|
| `opsmill` | extension | 1.3.1 |
| `reconcile-opsmill` | preset | 1.1.0 |
| `taskstoissues-jira` | preset | 1.0.0 |

### opsmill 1.3.1

#### Fixed
- `extract`: knowledge and guideline source markers now point to the archived
  spec path (`specs/archive/<spec-name>`), matching the ADR rule, so references
  no longer break after Phase 4 archives the spec. The Knowledge updates
  section gains a "create a new one if needed" branch, for parity with
  Guidelines updates (opsmill/opsmill-speckit#10).

#### Changed
- `extension.version` bumped `1.3.0` → `1.3.1`.

## [1.3.0] - 2026-09-12

| Component | Kind | Version |
|---|---|---|
| `opsmill` | extension | 1.3.0 |
| `reconcile-opsmill` | preset | 1.1.0 |
| `taskstoissues-jira` | preset | 1.0.0 |

### opsmill 1.3.0

#### Added
- **Companion-extension fallbacks.** `implement` Phase 0 now resolves a
  review provider (`REVIEW_MODE`), and `prep` Phase 3 resolves a critique
  provider (`CRITIQUE_MODE`), by running a literal shell check for
  `.specify/extensions/<id>/` and the installer's `.specify/extensions/.registry`
  record — both installer-written and harness-independent. When a companion
  extension is missing, the phase runs a reduced built-in reviewer/critic in a
  clean-context subagent instead of silently skipping the gate. Where no
  subagent dispatch exists either, the mode is `none` and the run says so.
- A half-installed extension (files on disk, command never registered)
  downgrades at invocation time: if `speckit-review-run` / `speckit-critique-run`
  cannot be invoked, the phase drops to the fallback branch and reports the mode
  that actually ran, rather than reporting `extension` for a pass that did not
  happen.
- `implement` Phase 7 §5 now opens with a required `Review mode:` line, and
  §6 must record any non-`extension` mode as an autonomous decision.
- `implement` gains a review blocking rule: `REVIEW_MODE: none` marks the run
  `INCOMPLETE` and makes "install the review extension and re-run the review"
  the first next step, mirroring the existing local-pass-evidence rule.
- `auto` Completion must now state the `CRITIQUE` and `REVIEW` coverage of the
  run, leading with it when either gate was degraded.
- README: companion extensions documented as soft dependencies, plus a
  Troubleshooting section covering the upstream `review` install failure on
  spec-kit 1.0.x (opsmill/opsmill-speckit#16) and the `REVIEW: none` state.

#### Changed
- `extension.version` bumped `1.2.0` → `1.3.0` (opsmill/opsmill-speckit#17).
- **Status-line contract — field order changed.** `prep` now emits a `CRITIQUE:`
  field and `implement` a `REVIEW:` field, both inserted **before** `REASON:`:
  - `STATUS: <READY|BLOCKED> | SPEC_DIR: <path> | CRITIQUE: <extension|fallback|none|n/a> | REASON: <...>`
  - `STATUS: <DONE|INCOMPLETE|BLOCKED> | SPEC_DIR: <path> | REVIEW: <extension|fallback|none|n/a> | REASON: <...>`

  `STATUS` and `SPEC_DIR` keep their position and meaning, but `REASON` moves
  from the third field to the fourth, so anything reading it by index needs
  updating. Shipped as a minor bump rather than a major one (review call on
  opsmill/opsmill-speckit#17) because the consumer audit found no such reader:
  `auto` in this extension (updated here) is the only parser, `infrahub-speckit`
  does not read these lines at all — it ships three route commands and no status
  parsing — and an org-wide code search for `SPEC_DIR` returns only vendored
  copies of this extension.

## [1.2.0] - 2026-08-19

| Component | Kind | Version |
|---|---|---|
| `opsmill` | extension | 1.2.0 |
| `reconcile-opsmill` | preset | 1.1.0 |
| `taskstoissues-jira` | preset | 1.0.0 |

### opsmill 1.2.0

#### Added
- `speckit.opsmill.qa` — produces a manual QA checklist at
  `FEATURE_DIR/qa-checklist.md` that walks a human tester through
  verifying the just-implemented feature (scope, prerequisites, setup,
  test scenarios, edge cases, teardown, sign-off). Manual / user-facing
  only; automated test suites are intentionally out of scope. Not wired
  to any hook by default — run it manually, or re-wire it at
  `after_implement` on the consumer side (snippet in README)
  (opsmill/opsmill-speckit#5).
- `tags` gains `qa` for registry discoverability.
- README: the `critique` and `review` companion extensions, whose
  `speckit-critique-run` and `speckit-review-run` skills `prep`, `auto` and
  `implement` invoke, are listed under Requires with install commands
  (opsmill/opsmill-speckit#9).

#### Changed
- `extension.version` bumped `1.1.0` → `1.2.0`.
- `extension.description` updated to cover the QA checklist command.

#### Fixed
- `retrospect`: the issue-creation skill reference follows the skill renames
  in opsmill-skills, first `create-issue` → `creating-issues`
  (opsmill/opsmill-speckit#8), then `creating-issues` →
  `opsmill-dev-creating-issues` (opsmill/opsmill-speckit#11).

### reconcile-opsmill 1.1.0

#### Added
- **`reconcile-opsmill`** (preset version `1.1.0`) — first release, versioned to the preset collection (there is no released `1.0.0`).
  Spec-kit preset (`schema_version: "1.0"`,
  `requires.speckit_version: ">=0.8.0"`) that declares one command
  override under `provides.templates`: `type: command`,
  `name: speckit.reconcile.run`,
  `file: commands/speckit.reconcile.run.md`,
  `replaces: speckit.reconcile.run` (default `replace` strategy).
  Installable independently via:

  ```bash
  git clone https://github.com/opsmill/opsmill-speckit
  specify preset add --dev opsmill-speckit/presets/reconcile-opsmill
  ```

  Overrides `speckit.reconcile.run` — the drift-fixing command of the
  [stn1slv/spec-kit-reconcile](https://github.com/stn1slv/spec-kit-reconcile)
  extension — so OpsMill can adapt the command body to its repo
  structure without forking the upstream extension. The override only
  registers when the `reconcile` extension is installed in the
  consumer repo (`.specify/extensions/reconcile/`).

  OpsMill adaptations over the upstream body (one commit each in the
  preset's git history):
  - Remediation tasks placed in `## Phase <N>:` blocks (new
    `## Phase <max+1>: Remediation — Gap Report` when no phase fits)
    instead of upstream's `## Remediation: Gaps` heading, which the
    `taskstoissues-jira` fan-out would silently skip.
  - `[P]` restored to the core spec-kit meaning ("can run in
    parallel") instead of upstream's priority/urgency flag.
  - Compliance gate additionally loads MUSTs from `dev/guidelines/`
    and decisions from `dev/adr/` alongside
    `.specify/memory/constitution.md`.
  - Sync Impact Report's Next Step is Jira-aware when `dev/jira.yml`
    exists, warning against wholesale `/speckit.taskstoissues`
    re-runs.

#### Provenance
`reconcile-opsmill` derives from the upstream `commands/reconcile.md`
(stn1slv/spec-kit-reconcile @ `886f1dd`): the verbatim lift is this
preset's baseline commit in git history, and the first released version
is `1.1.0`, carrying the OpsMill adaptations listed above. Upstream is MIT-licensed by Stanislav
Deviatov; the license ships in `reconcile-opsmill/LICENSE`.

## [1.1.0] - 2026-06-19

| Component | Kind | Version |
|---|---|---|
| `opsmill` | extension | 1.1.0 |
| `taskstoissues-jira` | preset | 1.0.0 |

### opsmill 1.1.0

#### Added
- Three autonomous-workflow commands (authored from scratch, not lifts):
  - `speckit.opsmill.auto` — runs the full pipeline end-to-end (prep +
    implement) autonomously, stopping before extract.
  - `speckit.opsmill.prep` — runs the preparation phases
    (specify → plan → critique → tasks → spec/ask alignment check),
    stopping before implementation. Emits a machine-readable
    `STATUS: <READY|BLOCKED> | SPEC_DIR: … | REASON: …` final line so
    `auto` can detect failure and hand off the spec dir deterministically.
  - `speckit.opsmill.implement` — runs the implementation + review tail from
    an existing `tasks.md` in clean-context subagents, then emits a final
    report and a `STATUS: <DONE|INCOMPLETE|BLOCKED> | …` final line. Phase 0
    stop-conditions abort (rather than pause) when run under the autonomous
    parent.
- `tags` gains `auto`, `prep`, `implement`, `autonomous` for registry
  discoverability.

#### Removed
- The `after_implement` → `speckit.opsmill.extract` hook. Extract is now an
  explicit manual follow-up the user runs after reviewing the implementation
  report; `auto` deliberately stops before it.

#### Changed
- `extension.version` bumped `1.0.0` → `1.1.0`.
- `extension.description` updated to cover the autonomous end-to-end workflow.
- `extract` writes ADRs in the MADR layout used by infrahub and infrahub-mcp:
  file `nnnn-kebab-case-title.md` (4 digits, no `adr-` prefix, previously
  `adr-NNN-title.md`) and heading `# N. <Title>` (previously `# ADR-NNN:`)
  (opsmill/opsmill-speckit#6).

### taskstoissues-jira 1.0.0

#### Added
- **`taskstoissues-jira`** (preset version `1.0.0`) — initial release of
  the collection's first preset. Spec-kit preset
  (`schema_version: "1.0"`, `requires.speckit_version: ">=0.8.0"`) that
  declares one command override under `provides.templates`:
  `type: command`, `name: speckit.taskstoissues`,
  `file: commands/speckit.taskstoissues.md`,
  `replaces: speckit.taskstoissues` (default `replace` strategy).
  Installable independently via:

  ```bash
  specify preset add taskstoissues-jira \
    --from https://github.com/opsmill/opsmill-speckit/archive/refs/heads/main.zip \
    --subdir presets/taskstoissues-jira
  ```

  Overrides the native `/speckit.taskstoissues` to fan `tasks.md` out
  into Jira issues under a single Epic — one issue per `## Phase N:`
  block, with `Blocks` links derived from `T<NNN>` mentions
  (transitively reduced). Talks to Atlassian through the Atlassian MCP.
  Project config lives at `dev/jira.yml` in the consumer repo; the
  assignee is the user authenticated to the Atlassian MCP (resolved via
  `atlassianUserInfo`). See
  [`taskstoissues-jira/README.md`](presets/taskstoissues-jira/README.md) for the
  full configuration model and behavior.

#### Provenance
`taskstoissues-jira` is ported from the Infrahub preset in
[opsmill/infrahub#9208](https://github.com/opsmill/infrahub/pull/9208).
Generalized for cross-repo reuse:
- Project key + Epic key regex driven by `default_project_key` from
  config rather than hardcoded `IFC`.
- Custom field IDs reduced to placeholders (`customfield_XXXXX`);
  operator resolves real IDs via `getJiraIssueTypeMetaWithFields`.
- Preset id renamed from `infrahub` to `taskstoissues-jira` so the
  install path reads as a portable Jira-flavored override of
  `speckit.taskstoissues` rather than a single-product preset.

## [1.0.0] - 2026-05-11

| Component | Kind | Version |
|---|---|---|
| `opsmill` | extension | 1.0.0 |

### opsmill 1.0.0

#### Added
- Initial release. Single spec-kit extension (`id: opsmill`,
  `schema_version: "1.0"`, `requires.speckit_version: ">=0.8.0"`) providing:
  - `speckit.opsmill.extract` — knowledge / guidelines / ADR extraction
    from completed spec directories.
  - `speckit.opsmill.retrospect` — session retrospective with
    user-approved disposition routing.
  - `speckit.opsmill.summary` — flow-level session summary in the
    active feature directory.
- `requires.scripts: ["check-prerequisites.sh"]` declared (script is shipped
  by spec-kit core; not vendored here).
- Two opt-in hooks declared in `extension.yml` so the commands auto-prompt
  during the SDD flow:
  - `after_implement` → `speckit.opsmill.extract`
  - `after_taskstoissues` → `speckit.opsmill.summary`
  Both `optional: true`; users are prompted before each fires.

#### Provenance
Command bodies are lifted from `opsmill/styrmin/.specify/extensions/`:
- `commands/extract.md` from `extract/commands/extract.md`. Single edit:
  line 255 self-reference `speckit.extract` rewritten to
  `speckit.opsmill.extract`.
- `commands/retrospect.md` from `retrospect/commands/retrospect.md`.
  Verbatim, no edits.
- `commands/summary.md` from `summary/commands/run.md` (renamed). Single
  edit: line 62 self-reference `/speckit.summary.run` rewritten to
  `/speckit.opsmill.summary`.

#### Smoke test, 2026-05-11T18:05:00Z

- ZIP install: PASS — Created `/tmp/opsmill-speckit-smoke/opsmill-speckit-v1.0.0.zip` from committed HEAD; contents verified (1185 bytes extension.yml, all three command files).
- Three commands discovered: PASS — `specify extension list` output shows "OpsMill Speckit Workflow (v1.0.0)" with 3 commands enabled:
  - `speckit.opsmill.extract` — Extract knowledge, guidelines, and ADRs from completed spec directories into the project documentation system.
  - `speckit.opsmill.retrospect` — Run a session retrospective that surfaces context-management gaps and routes them to approved follow-up actions.
  - `speckit.opsmill.summary` — Produce a flow-level timeline of the current Claude Code session in the active feature directory.
- Discovery command used: `specify extension list`
- Command files verified in scratch project at `.specify/extensions/opsmill/commands/{extract,retrospect,summary}.md`.
