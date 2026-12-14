# reconcile-opsmill

A spec-kit preset that **overrides** `speckit.reconcile.run` — the drift-fixing command provided by the [stn1slv/spec-kit-reconcile](https://github.com/stn1slv/spec-kit-reconcile) extension — with the OpsMill-maintained command body. The command is a post-implementation gap closer: it takes a natural-language gap report, surgically updates the feature's `spec.md` and `plan.md`, and appends remediation tasks (`T###`) to `tasks.md`.

The preset exists so OpsMill can adapt the command body to its repo structure without forking the upstream extension. Its first release is `1.1.0`, versioned to match the preset collection. The command body started as a verbatim lift of the upstream body — preserved as the baseline commit in this preset's git history — with the OpsMill adaptations layered on top:

- **Phase-block task placement** — remediation tasks land under existing `## Phase <N>:` blocks or a new `## Phase <max+1>: Remediation — Gap Report` block, never under non-phase headings (which the [`taskstoissues-jira`](../taskstoissues-jira/README.md) fan-out would silently skip).
- **Core `[P]` semantics** — `[P]` means "can run in parallel" (spec-kit core), not upstream's priority/urgency flag.
- **OpsMill compliance gate** — the CRITICAL-conflict check loads MUSTs from `dev/guidelines/` and decisions from `dev/adr/` in addition to `.specify/memory/constitution.md`.
- **Jira-aware Next Step** — when `dev/jira.yml` exists, the Sync Impact Report notes the remediation tasks have no Jira issue yet and warns against wholesale re-runs of `/speckit.taskstoissues`.

## Install

Installed by the `opsmill-sdd` bundle, which also installs the `reconcile` extension: see [Install](https://github.com/opsmill/opsmill-speckit#install) in the repo README.

After install, `/speckit.reconcile.run` resolves to this preset's command body instead of the extension's.

## Usage

Name the feature directory, then describe the implementation drift in plain text:

```bash
/speckit.reconcile.run specs/007-invoice-settings Backend exists, but React screen is unreachable; need sidebar link and route
```

The feature directory is required and must resolve to exactly one directory; the command does not fall back to the active feature. This is the same argument order as the `reconcile` extension's own command and its `after_implement` hook prompt.

Optional scope flags go right after the feature directory: `--spec-only`, `--plan-only`, `--tasks-only`. Several flags combine. A flag written later in the gap report is report text.

## Provenance

The command body is derived from `commands/reconcile.md` in
[stn1slv/spec-kit-reconcile](https://github.com/stn1slv/spec-kit-reconcile)
at commit `886f1dd`, lifted verbatim as this preset's baseline commit and
then adapted (released as preset `1.1.0`) — the per-commit history on this
directory documents each divergence from upstream. Upstream is MIT-licensed by
Stanislav Deviatov; the license ships alongside in
[`LICENSE`](LICENSE).
