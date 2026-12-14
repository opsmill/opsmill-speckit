# opsmill-speckit

OpsMill house [spec-kit](https://github.com/github/spec-kit) repo. It holds:

1. **Extension `opsmill`** — seven workflow commands under the `opsmill`
   namespace:
   - `/speckit.opsmill.auto` — start the `opsmill-auto` workflow, which runs
     the full pipeline end-to-end (prep + implement) autonomously, making all
     decisions without pausing, then report its result. Stops before extract.
   - `/speckit.opsmill.prep` — start the `opsmill-prep` workflow, which runs
     the preparation phases (specify → plan → critique → tasks → spec/ask
     alignment check) autonomously, then report its result. Stops before
     implementation.
   - `/speckit.opsmill.implement` — start the `opsmill-implement` workflow,
     which implements an existing `tasks.md` chunk by chunk, reviews the
     result and writes a final report, then report its result. A `tasks.md`
     split into pull request phases is implemented one phase per stacked
     branch (see [Stacked delivery](#stacked-delivery)).
   - `/speckit.opsmill.extract` — extract durable knowledge, guidelines, and
     ADRs from completed spec directories into `dev/knowledge/`,
     `dev/guidelines/`, `dev/adr/`.
   - `/speckit.opsmill.retrospect` — run a session retrospective that surfaces
     context-management gaps and routes them to `fix-now`, `open-pr`,
     `github-issue`, or `local-only` dispositions.
   - `/speckit.opsmill.summary` — produce a flow-level timeline of the current
     Claude Code session next to `spec.md` / `plan.md` in the active feature
     directory.
   - `/speckit.opsmill.qa` — produce a manual QA checklist (`qa-checklist.md`)
     next to `spec.md` / `plan.md` so a human tester can verify the
     just-implemented feature step-by-step.

   The extension also holds the commands that the workflows run as phases:
   `speckit.opsmill.prep-critique`, `speckit.opsmill.prep-align` and
   `speckit.opsmill.prep-realign` for `opsmill-prep`, and
   `speckit.opsmill.implement-chunk`, `speckit.opsmill.implement-review` and
   `speckit.opsmill.implement-report` for `opsmill-implement`.

2. **Presets** — drop-in overrides for spec-kit commands (native or
   extension-provided). Four ship:
   - [`taskstoissues-jira`](presets/taskstoissues-jira/README.md) — overrides
     `/speckit.taskstoissues` with a Jira-flavored implementation that syncs
     `tasks.md` with Jira issues under a single Epic (one issue per
     `## Phase N:` block, updated in place when it exists) via the Atlassian
     MCP.
   - [`reconcile-opsmill`](presets/reconcile-opsmill/README.md) — overrides
     `/speckit.reconcile.run` from the
     [stn1slv/spec-kit-reconcile](https://github.com/stn1slv/spec-kit-reconcile)
     extension with an OpsMill-adapted command body: remediation tasks
     stay inside `## Phase <N>:` blocks, `[P]` keeps its core
     "parallelizable" meaning, the compliance gate reads
     `dev/guidelines/` + `dev/adr/`, and the report is
     Jira-aware.
   - [`critique-opsmill`](presets/critique-opsmill/README.md) — overrides
     `/speckit.critique.run`, whose upstream version looks for its script in
     the wrong folder. Requires the `critique` extension.
   - [`jira-branch`](presets/jira-branch/README.md) — overrides
     `/speckit.git.feature` so that a feature branch needs a JPD or Jira
     reference. Requires the git extension.

## Bundles

Repos install opsmill-speckit only through one of its two bundles, which pin
every component at an exact version:

| Bundle | For | Installs |
|---|---|---|
| [`opsmill-sdd`](bundles/opsmill-sdd/README.md) | every repo | `opsmill`, `checkpoint`, `critique` with `critique-opsmill`, `reconcile` with `reconcile-opsmill`, and the workflows `opsmill-prep`, `opsmill-implement` and `opsmill-auto` |
| [`opsmill-jira`](bundles/opsmill-jira/README.md) | repos that track their work in Jira | everything in `opsmill-sdd`, plus `jira-branch`, `taskstoissues-jira` and the `git` extension |

`checkpoint`, `critique` and `reconcile` are third-party extensions, pinned in
the [opsmill catalogs](catalog/README.md). [`CHANGELOG.md`](CHANGELOG.md)
lists the version of every bundle and component in each release.

## Requires

- Spec Kit 1.2.6 or later. CI installs both bundles on that version for each
  pull request, and on the latest Spec Kit every week.
- `check-prerequisites.sh` (shipped by spec-kit core; present at
  `.specify/scripts/bash/check-prerequisites.sh` in any spec-kit-initialized
  repo). Used by the `summary` command via the `{SCRIPT}` placeholder.
- PyYAML for the Python that spec-kit's scripts run: `python3`, or the one set
  in `SPECKIT_PYTHON_EXECUTABLE`. spec-kit needs it to read the presets'
  manifests; without it, `/speckit.plan` cannot prepare `plan.md`. In a repo
  whose Python environment provides PyYAML, the extension's
  [agent hooks](#agent-hooks-for-pyyaml) point spec-kit at that environment.
- The `gh stack` extension of GitHub CLI, for a `tasks.md` split into pull
  request phases (see [Stacked delivery](#stacked-delivery)):
  `gh extension install github/gh-stack`.

Recommended: the `pr-review-toolkit` Claude Code plugin, which gives
`implement` its full review pass (see [Review plugin](#review-plugin)).

## Install

### 1. Declare the opsmill catalogs, once per repo

A bundle cannot add the catalogs that its components come from: Spec Kit
looks them up in the catalogs that the project declares
([Spec Kit bundles reference](https://github.com/github/spec-kit/blob/v1.2.4/docs/reference/bundles.md#publish-a-bundle)).
Run `specify init` first if the repo has no `.specify/` folder. Then copy the
four files of [`catalog/specify/`](catalog/specify/) into `.specify/` and
commit them:

```bash
for kind in extension preset workflow bundle; do
  curl -fsSL -o ".specify/$kind-catalogs.yml" \
    "https://raw.githubusercontent.com/opsmill/opsmill-speckit/main/catalog/specify/$kind-catalogs.yml"
done
```

- A project's extension, preset or workflow catalog file replaces Spec Kit's
  built-in catalogs, so these files list Spec Kit's `default` and `community`
  catalogs again after the opsmill one
  ([Spec Kit catalogs reference](https://github.com/github/spec-kit/blob/v1.2.4/docs/reference/catalogs.md#inspect-and-manage-catalog-sources)).
  The bundle catalog file adds to the built-in bundle catalogs.
- The command replaces these files if the repo already has them. When the repo
  declares other catalogs, copy the `opsmill` entry of each file into the
  repo's file instead.
- A developer can instead copy the same files into `~/.specify/`, once per
  machine.
- Do not use the `SPECKIT_*_CATALOG_URL` environment variables: they replace
  every catalog, including Spec Kit's own.

`specify extension catalog list`, `specify preset catalog list`,
`specify workflow catalog list` and `specify bundle catalog list` show the
catalogs that the project uses.

### 2. Install one bundle

```bash
specify bundle install opsmill-sdd    # every repo
specify bundle install opsmill-jira   # repos that use Jira, instead of opsmill-sdd
```

`opsmill-jira` includes `opsmill-sdd`, so a repo installs only one of them.
`specify bundle list`, `specify extension list` and `specify preset list`
show what is installed.

To move to the versions of a later release, run
`specify bundle update <bundle-id>`. A bundle does not remove components that
it never installed.

### 3. Ignore the run state of the workflows

Add `.specify/workflows/runs/` to the repo's `.gitignore` and commit it.
Spec Kit keeps the state of each workflow run there, with absolute paths of the
machine. The commit steps of the workflows add every change with `git add -A`
and rely on that line to leave the run state out: a workflow stops before its
first phase, with a `BLOCKED:` reason, when the folder is not ignored.

### Local development

From a working tree, install a component without the catalogs:

```bash
specify extension add --dev /path/to/opsmill-speckit
specify preset add --dev /path/to/opsmill-speckit/presets/<preset-id>
```

### Review plugin

[`pr-review-toolkit`](https://github.com/anthropics/claude-plugins-official/tree/main/plugins/pr-review-toolkit)
is a Claude Code plugin whose review agents `implement` runs: five in
parallel, then `code-simplifier` alone, whose edits become findings and are
discarded. Without it, `implement` uses `/code-review` at the `medium` effort
level if available. In Claude Code:

```text
/plugin install pr-review-toolkit@claude-plugins-official
```

When the critique or review provider is missing, `prep`, `auto`, and
`implement` fall back to a reduced built-in critique or review subagent. The
fallback is always reported on the machine-readable status line (`CRITIQUE:` /
`REVIEW:`), in the `coverage:` lines of the result of a workflow run, and in
the run summary, so a degraded run is never silent.

## Upgrading from 1.4.1 or earlier

In a repo that installed opsmill-speckit 1.4.1 or earlier component by component:

1. Remove the `review` extension if the repo has it. It does not install on
   Spec Kit 1.x: `specify extension remove review`.
2. Upgrade the CLI to Spec Kit 1.2.6 or later, for example with
   `uv tool install specify-cli --force`, then run
   `specify integration upgrade claude`.
3. Remove the components of 1.4.1 or earlier that the repo has (`specify extension list` and
   `specify preset list` show them). A component installed on its own at
   another version does not satisfy a bundle's pin, and a bundle never takes
   over a component installed on its own
   ([Spec Kit bundles reference](https://github.com/github/spec-kit/blob/v1.2.4/docs/reference/bundles.md#install-a-bundle)):

   ```bash
   specify preset remove critique-opsmill
   specify preset remove reconcile-opsmill
   specify preset remove jira-branch
   specify preset remove taskstoissues-jira
   specify extension remove opsmill
   specify extension remove critique
   specify extension remove checkpoint
   specify extension remove reconcile
   ```

   Also remove the
   [`infrahub` preset](https://github.com/opsmill/infrahub/tree/4d9fd0f0a469217aada697cb5ef306f7ef485f78/dev/spec-kit/presets/infrahub)
   copied from opsmill/infrahub, which `jira-branch` replaces:
   `specify preset remove infrahub`.

   Some repos also copied an `infrahub` extension, the folder
   `.specify/extensions/infrahub/`. Its `before_specify` hook runs
   `speckit.infrahub.feature`, a command of the `infrahub` preset, and it is
   not optional: once the preset is removed, every specify phase calls a
   command that does not exist. `specify extension remove infrahub` reports
   that it is not installed, because the extension was copied rather than
   installed. Remove it by hand:

   - delete the folder `.specify/extensions/infrahub/`;
   - in `.specify/extensions.yml`, delete the `infrahub` entry under
     `installed` and the hook whose `extension` is `infrahub` under
     `before_specify`.

   A repo that will install `opsmill-jira` also removes the `git` extension
   if older Spec Kit releases installed it with `specify init`:
   `specify extension remove git`. Otherwise the bundle stops with "pins
   extension 'git' to 1.0.1, but 1.0.0 is installed". The bundle installs `git`
   again at the version it pins.

   Removing `opsmill` also removes the hooks that the repo added for it in
   `.specify/extensions.yml` (see [Hooks](#hooks-auto-fire-during-sdd)): copy
   them before, and add them back after step 4.
4. [Declare the opsmill catalogs](#1-declare-the-opsmill-catalogs-once-per-repo),
   [install one bundle](#2-install-one-bundle) and
   [ignore the run state of the workflows](#3-ignore-the-run-state-of-the-workflows).
5. Add the [agent hooks](#agent-hooks-for-pyyaml) that point spec-kit's
   scripts at the project's Python environment. In a repo without a Python
   environment that provides PyYAML, each developer makes PyYAML available to
   the Python that spec-kit's scripts run instead (see [Requires](#requires)).

To roll back, restore `.specify/` and `.claude/` from git and reinstall the
previous Spec Kit CLI.

## Workflows

`opsmill-sdd` installs three Spec Kit workflows
([Spec Kit workflows reference](https://github.com/github/spec-kit/blob/v1.2.4/docs/reference/workflows.md)):

- `opsmill-prep` prepares a feature in one step per phase: specify, plan,
  critique, tasks, then a check of the spec against the request. It commits
  after each phase. The workflow file states when a phase is repeated, and how
  often:
  - It stops before the first phase when the working tree has uncommitted
    changes.
  - Plan and critique are repeated while the critique verdict is `RETHINK`,
    three passes at most.
  - The whole pass is repeated while the check finds significant drift between
    the spec and the request, with two remediation passes at most.
  - At a limit, the run stops with an error. It also stops when the check
    cannot read the PRD that the request points to.
- `opsmill-implement` implements a spec directory in one step per phase: one
  step per chunk of `tasks.md`, each in its own agent process, then one review
  and one report.
  - It stops before the first chunk when `spec.md`, `plan.md` or `tasks.md` is
    missing, or when the working tree has uncommitted changes.
  - When `tasks.md` has pull request phases, it runs one pass per phase, each
    on its own branch: its chunks, one review of its diff, and one report. Its
    `phase` input limits the run to one phase. See
    [Stacked delivery](#stacked-delivery).
  - The chunk step is repeated while the phase has unticked tasks and the
    last chunk ticked at least one, with twenty chunks at most.
  - The run ends with an error unless the report ends with `STATUS: DONE`.
- `opsmill-auto` runs `opsmill-prep`, then `opsmill-implement` on the new spec
  when `opsmill-prep` completed. Otherwise it stops with an error.

```bash
specify workflow run opsmill-auto -i spec="<feature description, or ticket URL>"
```

In a Claude Code session, `/speckit.opsmill.prep`, `/speckit.opsmill.implement`
and `/speckit.opsmill.auto` each start their workflow with
`specify workflow run`, tell which phase starts, and report the result of the
run.

After a run started from a terminal, this command prints its result:

```bash
python3 .specify/extensions/opsmill/scripts/python/workflow_result.py
```

It prints the phases that started, their verdicts, one `coverage:` line for
the critique and for the review, and the reason of a run that stopped. A
critique or a review of reduced coverage does not stop the run: only its
`coverage:` line reports it.

Spec Kit runs each step with `claude -p`, without an interactive session, so
Claude Code can only use the tools it is allowed beforehand:

- Claude Code ignores the `permissions.allow` list of `.claude/settings.json`
  in a folder that it was never opened in. Open Claude Code once in the repo
  and accept the trust dialog.
- Instead, pass the tools for one run in
  `SPECKIT_INTEGRATION_CLAUDE_EXTRA_ARGS`, for example
  `--allowedTools Read Edit Write Glob Grep Skill Task TodoWrite 'Bash(git:*)'`.
  The steps run `git` commands, and `implement` commits with `git add` and
  `git commit`.
- A hook that rewrites shell commands before Claude Code checks them changes
  what to allow. With the rtk hook, `git status` runs as `rtk git status`, so
  also allow `'Bash(rtk:*)'`.
- A tool that is not allowed is refused, and the command reports what it could
  not do. Allow the commands that the repo's tests need.
- A rule that ends in `:*` matches its prefix only when a space or the end of
  the command follows it. `'Bash(python3 .specify/:*)'` does not allow
  `python3 .specify/extensions/opsmill/scripts/python/workflow_result.py`:
  allow `'Bash(python3 .specify/*)'` instead.
- When the specify, plan or tasks phase writes no `spec.md`, `plan.md` or
  `tasks.md`, often because a tool was refused, `opsmill-prep` stops at that
  phase. `workflow_result.py` prints a `BLOCKED:` line that names the phase.

Spec Kit keeps each run in `.specify/workflows/runs/<run-id>/`, including the
verdicts of the critique and of the alignment check. `specify workflow status <run-id>` shows a run, and
`specify workflow resume <run-id>` resumes a failed one.

The repo's `.gitignore` must ignore that folder (see
[Install](#3-ignore-the-run-state-of-the-workflows)).

## Stacked delivery

`opsmill-prep` writes `tasks.md` as one phase per pull request.
`opsmill-implement` then puts each phase on its own branch with
[`gh stack`](https://gh.io/stacks), so that a feature reaches review as a
stack of small pull requests.

### Pull request phases in `tasks.md`

```markdown
## Phase 1: PR A — Fingerprint storage

**Base:** `develop`
**Estimate:** 350 changed lines

Add the record model, the queries and the repository, with their tests.

- [ ] T001 Write the repository tests
- [ ] T002 Add the repository

## Phase 2: PR B — Branch cleanup

**Base:** A
**Estimate:** 120 changed lines

Remove the records of a deleted branch.

- [ ] T003 ...
```

- `**Base:**` is the trunk branch, for a pull request that starts from the
  trunk, or the letter of the pull request that it stacks on.
- A pull request stays under about 400 changed lines, tests included. A larger
  one is split into stacked pull requests along cohesive seams.
- A pull request that depends on no other starts from the trunk, isolated. The
  others form a stack, in dependency order.
- Only the pull requests whose change a user can notice have a changelog task.
- No pull request leaves the product broken before a later one lands. For
  example, data is copied to its new place before a later pull request deletes
  its old source.
- An optional `**Jira:**` line holds the key of the Jira issue of the pull
  request, for the tracking page. An optional `**Branch:**` line names an
  existing branch.

Example: the
[`tasks.md` of IFC-2167](https://github.com/opsmill/infrahub/blob/docs/ifc-2167-fingerprint-delivery/dev/specs/ifc-2167-placeholder-automations/tasks.md)
in opsmill/infrahub ([#12015](https://github.com/opsmill/infrahub/pull/12015)):
six stacked pull requests, A to F, and one isolated pull request, G.

A `tasks.md` without pull request phases is implemented as before, on the
current branch.

### Branches

`opsmill-implement` needs the `gh stack` extension of GitHub CLI, and stops
with a `BLOCKED:` line without it:

```bash
gh extension install github/gh-stack
```

Before the first chunk of a phase, it puts the work on the branch of that
phase:

| Phase | Command |
|---|---|
| First pull request of a stack, or an isolated one | `gh stack init --base <feature branch> <branch>` |
| Next pull request of a stack | `gh stack add <branch>`, from the branch of its base |

- The feature branch holds the spec documents. It is the trunk of every stack
  of the feature, so each branch has `tasks.md`.
- The branch is named `<prefix>-<letter>-<slug of the title>`. The prefix is
  the ticket key or the number that starts the name of the spec directory, for
  example `ifc-2167-a-fingerprint-storage`.
- Each phase gets its own chunks, one review of its diff and its own report.
  The report lists the pull requests in stack order, with their branch, base,
  changed lines, estimate and changelog task.
- A run without a `phase` implements the phases that have open tasks, one
  after the other. It stops after a phase whose report is not `DONE`.

To implement and review one pull request at a time:

```bash
specify workflow run opsmill-implement -i spec_dir=specs/008-foo -i phase=A
```

In Claude Code: `/speckit.opsmill.implement specs/008-foo PR A`.

The run never pushes. Publish the stack yourself:

```bash
gh stack submit          # or: gh stack submit --auto, to open drafts
gh stack sync            # after a base branch changes
```

### Tracking page

```bash
python3 .specify/extensions/opsmill/scripts/python/pr_stack.py page specs/008-foo
```

The command writes an HTML page under
`.specify/workflows/runs/opsmill-view/` and prints its path. The page draws
the trunk, the feature branch, and each pull request as a block on its base:
letter, title, branch, Jira key, open and done tasks, changed lines against the
estimate, and state (`to do`, `next`, `implemented`, `pushed`). It reads only
`tasks.md`, git and `gh stack view --json`.

`/speckit.opsmill.implement` and `/speckit.opsmill.auto` update the page while
the run goes on. In Claude Code, they publish it as an Artifact, at the same
URL after each phase. With another agent, they give the path of the file. The
page never stops a run.

### Jira

`/speckit.taskstoissues` from `taskstoissues-jira` keeps one issue per pull
request: `PR <letter> — <title>`, with the open tasks as a Jira task list. A
second run updates these issues instead of creating new ones, and the
`Blocks` links follow the stack.

## Commands

### `/speckit.opsmill.extract`

Analyzes one or more completed spec directories and extracts durable knowledge
into the project's documentation system (`dev/knowledge/`, `dev/guidelines/`,
`dev/adr/`), then marks each spec as extracted.

Accepts multiple specs as space-separated arguments and processes them
sequentially.

### `/speckit.opsmill.retrospect`

Runs a retrospective on the current agent session while the work is still
fresh in context. Identifies concrete improvements to the repository's
context-management surface area (`AGENTS.md`, `CLAUDE.md`,
`.claude/settings.json`, `.agents/skills/`, `.agents/commands/`,
`.specify/templates/`, `dev/knowledge/`, `dev/guides/`, `dev/guidelines/`,
`dev/adr/`) and routes them through user-approved dispositions.

Stays read-only until the user approves each disposition bucket.

### `/speckit.opsmill.summary`

Produces a flow-level summary of the current Claude Code session — executive
summary, chronological timeline, and outcomes — written into the active
feature directory next to `spec.md` / `plan.md`.

Supports `--since <commit|time>` to bound the summary window.

### `/speckit.opsmill.qa`

Produces a manual QA checklist at `FEATURE_DIR/qa-checklist.md` that walks
a human tester through verifying the just-implemented feature. Scope is
**manual / user-facing only** — exact commands, URLs, UI paths, and the
outputs to look for. Automated test suites are intentionally out of scope.

The checklist is organized into Scope, Prerequisites, Setup, Test Scenarios,
Edge Cases, Teardown, and Sign-off sections. Re-running on the same feature
prompts before overwriting; pass `--force` to skip the prompt, or any other
free-form text as scope guidance (e.g. `focus on the CLI surface`).

### `/speckit.taskstoissues` (preset override)

Provided by the [`taskstoissues-jira`](presets/taskstoissues-jira/README.md)
preset, not the extension. See [`presets/taskstoissues-jira/README.md`](presets/taskstoissues-jira/README.md)
for config (`dev/jira.yml`) and failure-mode details.

### `/speckit.reconcile.run` (preset override)

The `/speckit.reconcile.run` command comes from the
[stn1slv/spec-kit-reconcile](https://github.com/stn1slv/spec-kit-reconcile)
extension; the [`reconcile-opsmill`](presets/reconcile-opsmill/README.md)
preset overrides its body. See [`presets/reconcile-opsmill/README.md`](presets/reconcile-opsmill/README.md)
for provenance and behavior.

### `/speckit.critique.run` and `/speckit.git.feature` (preset overrides)

See [`critique-opsmill`](presets/critique-opsmill/README.md) and
[`jira-branch`](presets/jira-branch/README.md) for what they change.

## Hooks (auto-fire during SDD)

The extension registers one opt-in hook at install time. It prompts before
running (`optional: true`):

| Event | Command | Purpose |
|---|---|---|
| `after_taskstoissues` | `/speckit.opsmill.summary` | Capture the session timeline at the moment of handoff to the issue tracker. |

`/speckit.opsmill.extract`, `/speckit.opsmill.retrospect`, and
`/speckit.opsmill.qa` are not wired by default — they remain manual commands.
Extract is intentionally manual so the user can review the implementation
report before promoting content into `dev/`.

The `extension.yml` `hooks:` schema accepts one command per event. To fire
additional commands at the same event (or to re-wire `extract` or `qa` to
fire automatically after implement if you prefer that workflow), append
entries to your repo's `.specify/extensions.yml` registry. Example: fire
`extract` and `qa` at `after_implement` on the consumer side:

```yaml
# .specify/extensions.yml (consumer-side, snippet)
hooks:
  after_implement:
    - extension: opsmill
      command: speckit.opsmill.extract
      enabled: true
      optional: true
      prompt: "Extract knowledge, guidelines, and ADRs from the completed spec?"
    - extension: opsmill
      command: speckit.opsmill.qa
      enabled: true
      optional: true
      prompt: "Create QA testing checklist?"
```

## Agent hooks for PyYAML

spec-kit 1.2 reads the presets' manifests with PyYAML in `setup-plan.sh`,
`setup-tasks.sh`, `resolve-template.sh` and its own `create-new-feature.sh`. These scripts run `python3` from
the PATH, which often lacks PyYAML, unless `SPECKIT_PYTHON_EXECUTABLE` names
another interpreter. Until spec-kit stops needing PyYAML in these scripts
([github/spec-kit#4674](https://github.com/github/spec-kit/pull/4674)), the
extension ships hooks that point them at the project's Python environment:
`.venv`, or the directory in `UV_PROJECT_ENVIRONMENT`.
In a linked git worktree that has no such environment, the hooks use the
main checkout's.

| Script in `.specify/extensions/opsmill/scripts/` | Agent | What it does |
|---|---|---|
| `bash/python-env.sh` | Claude Code, at session start | Sets `SPECKIT_PYTHON_EXECUTABLE` and `SPECKIT_PYTHON` for the session, when the environment can import PyYAML. Does nothing otherwise. |
| `bash/route-codex.sh` | Codex, before each shell command | Runs a command that is exactly one call of the four scripts above, from the repository root or by its absolute path, through `bash/python-run.sh`, which sets the same variables for that command. Leaves other commands unchanged. |

A repo adds them once. The next `opsmill` upgrade updates the scripts, and
the entries below keep pointing at them.

`.claude/settings.json`:

```json
{
  "hooks": {
    "SessionStart": [
      {
        "matcher": "startup|resume|clear|compact",
        "hooks": [
          {
            "type": "command",
            "command": "\"$CLAUDE_PROJECT_DIR\"/.specify/extensions/opsmill/scripts/bash/python-env.sh"
          }
        ]
      }
    ]
  }
}
```

`.codex/hooks.json`:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "^Bash$",
        "hooks": [
          {
            "type": "command",
            "command": "sh -c '\"$(git rev-parse --show-toplevel)\"/.specify/extensions/opsmill/scripts/bash/route-codex.sh'"
          }
        ]
      }
    ]
  }
}
```

Codex runs project hooks only after each developer trusts them.

Codex runs a rewritten command without asking for approval. So the Codex hook
leaves a compound command unchanged, such as `cd specs && ../.specify/...` or
`OUT=$(...)`, and that command runs with `python3` from the PATH.

The extension does not declare these hooks as spec-kit `events:`, which would
write the Claude Code entry automatically. spec-kit writes such an entry with
the interpreter found when the extension is installed: `.venv/bin/python`, as
a path relative to the directory the agent starts in, when a `.venv` exists.
That entry fails for a developer without a `.venv`, or who starts the agent
in a subdirectory. spec-kit writes Codex entries only in repos that install
its Codex integration.

## Troubleshooting

### `implement` or `auto` reports `REVIEW: none` / `CRITIQUE: none`

No critique or review provider was available **and** the harness offered no
subagent dispatch, so no fallback was possible. `REVIEW: none` marks the run
`INCOMPLETE` by design. Install the missing bundle or the
[review plugin](#review-plugin), and re-run the gate over the same diff.

## Provenance

The `extract`, `retrospect`, and `summary` command bodies originated as lifts
from an internal spec-kit extensions set, with two surgical line edits to
update self-references to the namespaced form (`speckit.opsmill.<cmd>`); no
other content changes.

The `auto`, `prep`, and `implement` commands (added in 1.1.0) are authored
from scratch in this repo — they are **not** lifts. See `CHANGELOG.md`.

## License

Apache-2.0. See `LICENSE`.
