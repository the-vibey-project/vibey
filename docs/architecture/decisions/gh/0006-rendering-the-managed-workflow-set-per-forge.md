# Rendering the managed workflow set per forge

**Status:** proposed — needs operator ratification · **Date:** 2026-12-25 ·
**Cites:** sub-doctrines 8.b (`docs/governance/doctrines.md:165`, the forge default at `:182`), 12.c (`:656`), 10.e (`:592`); vibey-gh [ADR-0001](0001-forge-neutral-nouns.md), [ADR-0002](0002-forgejo-is-the-sovereign-default-forge.md) ·
**Issue:** [#808](https://github.com/the-vibey-project/vibey/issues/808), from #138

## Context

8.b makes self-hosted Forgejo the default forge, and every managed workflow template is written for GitHub Actions. Paths are under `src/vibey/infrastructure/gh/`.

- The templates live in one tree (`services/action.py:42`) and render into `.github/workflows` (`:48`).
- `render_workflow` substitutes repository values into each (`services/action.py:310-324`), including workflow names, so `workflow_run` chains agree (`models/workflow_names_config.py:9-16`).
- A comment trigger is rebuilt from `github.event.comment.body` during rendering (`services/action.py:544-551`).
- `installed()` compares each managed file with a fresh render and reports missing or stale files (`services/action.py:909`, `:948-960`). Which files are managed is `[install] workflows` (`services/action.py:106-117`).
- CI runs that check as `vibey-gh check --ci` (`.github/workflows/provenance.yml:40`).
- Required checks are GitHub check-run names, declared once (`.vibey-gh.toml:379-382`) and read by the bootstrap gate (`services/automation_bootstrap_gate.py:64-69`).
- A Forgejo forge adapter, branch rules and transport already exist (`services/forgejo_forge.py`, `services/forgejo_branch_rules.py`, `services/forgejo_transport.py`).
- `vibey-gh`'s config is already per repository: the template set, branches and names are keys (12.c).

### Inventory of the 21 templates

Counted from the files at this commit, comment lines excluded. `gh` calls are textual occurrences of a `gh <noun>` command.

| Template | `workflow_run` | `gh` calls | `uses:` beyond checkout and setup-python | permissions blocks / token refs | concurrency | step summary | `github.event.*` |
|---|---|---|---|---|---|---|---|
| `automation-bootstrap.yml` |  | 6 |  | 1 / 1 | yes | yes |  |
| `branch-health.yml` | yes |  |  (+ checkout/setup) | 2 / 1 | yes | yes | repository, workflow_run |
| `branch-intake.yml` |  | 3 |  | 1 / 1 | yes |  | deleted |
| `branch-sync.yml` |  | 3 |  (+ checkout/setup) | 3 / 3 | yes | yes | repository |
| `changelog.yml` |  |  |  (+ checkout/setup) | 2 / 1 | yes |  | pull_request, repository |
| `codeql.yml` |  |  | github/codeql-action/analyze, github/codeql-action/init (+ checkout/setup) | 1 / 0 |  |  |  |
| `conventional-commits.yml` |  | 1 |  (+ checkout/setup) | 1 / 2 | yes |  | pull_request, repository |
| `conversation.yml` |  | 3 | actions/upload-artifact, anthropics/claude-code-action (+ checkout/setup) | 3 / 5 | yes | yes | comment, issue, pull_request, repository, sender |
| `documentation.yml` |  | 1 | actions/upload-artifact, anthropics/claude-code-action (+ checkout/setup) | 2 / 2 |  | yes |  |
| `github-release.yml` | yes | 2 |  (+ checkout/setup) | 3 / 2 | yes |  | workflow_run |
| `issue-automation.yml` |  | 24 | actions/upload-artifact, anthropics/claude-code-action (+ checkout/setup) | 6 / 10 | yes | yes | issue, repository |
| `merge-train.yml` | yes | 2 |  (+ checkout/setup) | 1 / 3 | yes |  | repository, workflow_run |
| `pr-evaluate.yml` | yes | 11 |  (+ checkout/setup) | 4 / 5 | yes | yes | pull_request, repository, workflow_run |
| `pr-review.yml` |  | 56 | actions/download-artifact, actions/upload-artifact, anthropics/claude-code-action (+ checkout/setup) | 14 / 25 | yes | yes | pull_request, repository, workflow_run |
| `promote-to-main.yml` | yes |  | astral-sh/setup-uv (+ checkout/setup) | 1 / 2 | yes |  | workflow_run |
| `provenance.yml` |  |  |  (+ checkout/setup) | 1 / 0 | yes |  | pull_request |
| `release-repair.yml` | yes | 5 | actions/upload-artifact, anthropics/claude-code-action (+ checkout/setup) | 3 / 3 |  | yes | repository, workflow_run |
| `release-surfaces.yml` | yes | 8 | actions/configure-pages, actions/deploy-pages, actions/download-artifact, actions/upload-artifact, actions/upload-pages-artifact, oras-project/setup-oras (+ checkout/setup) | 4 / 6 | yes |  | repository, workflow_run |
| `repository-profile.yml` | yes | 10 |  (+ checkout/setup) | 1 / 3 |  | yes | repository, workflow_run |
| `ruleset-drift.yml` |  |  |  (+ checkout/setup) | 1 / 0 | yes | yes | repository |
| `skip-markers.yml` |  |  |  (+ checkout/setup) | 1 / 0 | yes |  | merge_group, pull_request, repository |

## Options considered

| | What it is | Drift test | 12.c | 10.e |
|---|---|---|---|---|
| A. One tree plus a dialect pass | `render_workflow` substitutes forge-specific pieces | One render per forge, same comparison | Forge is the existing `[platform] kind` key | One source, but the templates fill with placeholders for whole shell blocks |
| B. A second tree for Forgejo | `templates/workflows-forgejo/` | Simple per tree; nothing checks the two agree | Same | Two copies of every rule; they will diverge |
| C. Templates call `vibey-gh` for every forge interaction | The adapter does the forge work; the YAML holds only triggers, permissions and calls | Same comparison, much smaller files | Behaviour moves to keys and code | Forge logic lives once, in the adapters that exist |

## Decision

**C**, reached one template at a time, with a small dialect pass for what YAML itself must say.

- Every forge read and write in a template becomes a `vibey-gh` subcommand over the forge adapter. What stays in YAML (triggers, permissions, concurrency, `uses:`, runner labels, the summary file) is filled by `render_workflow` from a per-forge dialect object; there is one template tree.
- Destinations: `.github/workflows` for GitHub; `.forgejo/workflows` for Forgejo, chosen by `[platform] kind`.
- Drift: `installed()` renders for the configured forge and compares in that forge's directory. A managed file left in the other forge's directory is reported, not removed.
- Required-check names: a job's `name:` comes from one key, and the gate reads the same key through the dialect, which applies whatever decoration the forge adds to a check's name. The decoration is unverified (below), so nothing is encoded for Forgejo until it is observed.
- A template whose feature a forge lacks is not installed there, and `check` says so by name. It is never rendered as a silent no-op.

## Consequences

**Good.** Forge logic is testable against the in-memory forge; templates shrink; a third forge needs a dialect and an adapter, not a new tree.

**Bad.** It is a long migration, largest in `pr-review.yml` and `issue-automation.yml`. During it both kinds of template coexist. Subcommands need the adapter to cover calls it does not yet cover.

## Lanes this unblocks

| Slug-to-be | Title | Scope | Files |
|---|---|---|---|
| workflow-dialect | Forge dialect object and pass | Destination, check-name rule | `services/`, interface, test |
| dialect-drift | `installed()` per forge | Directory choice and leftovers | `services/action.py`, test |
| forge-cli-reads | Subcommands for the reads templates make | One noun at a time | `cli/gh/`, test |
| first-neutral-template | `skip-markers.yml` rendered for Forgejo | No `gh` calls, so it goes first | template, test |
| provenance-forgejo | `provenance.yml` for Forgejo | The drift gate itself | template, test |
| check-names | Gate reads dialect names | After the suffix is observed | gate, test |

## Open decisions for the operator

GitLab CI is not designed here. From #138, word for word and not answered:

> **GitLab priority:** with GitLab now declared-only, should GitLab CI templates wait until an adopter asks?

## Verification owed

None of these is asserted. Each is to be checked against a live Forgejo runner (the chart surface of #327).

| Fact | How to verify |
|---|---|
| Whether `workflow_run` triggers exist, and match on display name | A two-workflow probe repository |
| `concurrency` and `cancel-in-progress` behaviour | Two quick pushes |
| Whether `permissions:` blocks are honoured, and the token's scope | Attempt a write with a read-only block |
| Which `uses:` actions resolve, and from which registry | Run each action named in the table |
| Step summary support | Write to the file and look |
| `github.event.*` field parity | Dump the event payload per trigger |
| The check-name form a required-check rule matches | Protect a branch and read the status contexts |
| Runner labels and the secrets API | Register a runner; set a secret through the API |
