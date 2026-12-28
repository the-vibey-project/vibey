---
description: "Reference for vibey-gh, the repository delivery control plane inside vibey-engine: install, every command, every managed workflow, configuration defaults, and recovery."
---

# vibey-gh: carry a change from push to release through exact-head gates

A pull request passes its checks, then someone pushes one more commit. If the old green result
still counts, code that nobody checked can be merged and released.

> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** `vibey-gh` installs git hooks and GitHub Actions workflows. They
> carry a pushed branch through scans, review, merge, versioning, release and documentation. Every
> step is judged against the exact commit it applies to.
>
> It ships inside `vibey-engine`. Run `pip install vibey-engine`, then `vibey-gh install` and
> `vibey-gh check --ci`.
>
> A paid model key is **not** required for review. By default, a local model on your own runner
> reviews trusted authors' pull requests. Failing scans and conflicts go to a person.

This page is the full reference for people who install, run or extend `vibey-gh`. The paid options
`[pr_automation] paid_review`, `paid_repair` and `paid_conflict_resolution` all default to `false`.

**Where it lives.** `vibey-gh` is part of the vibey monorepo. Its code is in
[the-vibey-project/vibey](https://github.com/the-vibey-project/vibey) at
[`src/vibey/infrastructure/gh`](https://github.com/the-vibey-project/vibey/tree/develop/src/vibey/infrastructure/gh)
(vibey ADR-0021). It is not published on its own any more. The
[`vibey-engine`](https://pypi.org/project/vibey-engine/) package carries it, so
`pip install vibey-engine` installs it (vibey ADR-0037).

## What it is

Shipping a change safely usually means wiring a dozen GitHub Actions steps by hand. Those steps
drift out of sync. They skip a check without saying so, or they let a stale result approve code
that has since changed.

`vibey-gh` replaces that wiring with one event-driven, auditable contract. You push a branch, and
the tooling carries it through review, merge, release and documentation. It goes as far as your
configuration allows, and it stops when a person has to decide.

How much runs unattended depends on what you declare. With the defaults:

- the local model reviews a trusted author's pull request. This page calls that path the
  **sovereign lane**, because it runs on a machine you control;
- a failing scan, a merge conflict or an outside author's change waits for a person.

Three ideas make that safe to run unattended:

- **Exact-head evaluation.** The *head* is the newest commit on a branch, and its *SHA* is its ID.
  Every passing check, AI review and merge is tied to the exact current head SHA. A result for an
  older commit can never approve a newer one, even if nothing else about the pull request changed.
- **The merge train.** One automated process does the merging. It merges a pull request only when
  the exact current head is green, conflict-free and approved. Merges happen one at a time, so they
  do not race each other.
- **Dual-channel releases.** `develop` feeds a preview channel (TestPyPI and preview docs). `main`
  feeds a production channel (PyPI and production docs). The two are independent, so a preview
  build can never be mistaken for a production one.

Around those three sit provenance fingerprints, derived version numbers, documentation maintenance,
and branch realignment after a release. All are covered below.

**Standard library only.** `vibey-gh`'s own code imports nothing outside the standard library and
`vibey` itself. It ships inside `vibey-engine`, so installing it also installs that package's
dependencies.

> **In one sentence:** install `vibey-gh` once and describe your repository in `.vibey-gh.toml`.
> Exact-head gates then carry each change from first push to release, and stop when a person is
> needed.

## Start here

- **New to the project?** Start with [The mental model](#the-mental-model).
- **Evaluating it?** Read [Why vibey-gh](#why-vibey-gh), then
  [What happens after a push](#what-happens-after-a-push).
- **Installing it?** Follow [Requirements](#requirements), [Quick start](#quick-start) and the
  [Adoption checklist](#adoption-checklist).
- **Operating it?** Keep these nearby: [Workflows](#workflows),
  [Failure and recovery model](#failure-and-recovery-model), [Troubleshooting](#troubleshooting)
  and the [workflow reference](workflows.md).
- **Extending it?** Begin with [Architecture](#architecture), the
  [Security model](#security-model) and [CONTRIBUTING.md](../../CONTRIBUTING.md).

### What vibey-gh does and does not do

`vibey-gh` is a repository delivery control plane: it decides when a change may move to the next
step. It does not replace your test suite, your package builder or your application runtime.

Your repository decides what "correct" means. `vibey-gh` owns the steps around that evidence:

- when a result is current;
- when a repair is permitted;
- when a protected branch may advance;
- which release channel receives an artifact;
- what proof travels with it.

It is deliberately strict about four rules:

1. **Only exact-head evidence counts.** A green check or review for an older commit cannot
   authorize the current one.
2. **Repair may improve the work, never the standard.** Automation cannot lower coverage, remove a
   required job, soften an assertion, or disguise an operational failure as code.
3. **Permanent branches may advance but may never be deleted.** Managed workflows can merge into
   `develop` and `main`. No managed path emits a deletion refspec (the git push form that deletes a
   branch) for either.
4. **Untrusted work is data in privileged jobs.** Those jobs may read or edit source and logs. They
   never run contributor-controlled commands beside write credentials.

## The mental model

Think of `vibey-gh` as an assembly line for your repository's changes. You push code to a branch.
The tooling then does the work that would otherwise have you watching an Actions tab or clicking
"merge":

1. It opens a pull request.
2. It waits for your tests to pass.
3. It has an AI reviewer look for problems. By default, that is a local model on your own runner.
4. It attempts a bounded automatic fix if something is wrong and you have declared a repair lane.
5. It merges the result once everything checks out.
6. It derives a new version number, publishes the package and updates the documentation site.

Every step is tied to the exact commit that was reviewed, so a stale result approves nothing.

Some steps need a person: a missing secret, a failing external service, or a request too ambiguous
to act on. The automation then stops and says so instead of guessing.

The rest of this page assumes you have not met these steps before. Later sections add
project-specific terms and configuration to this picture.

## Why vibey-gh

GitHub can run tests. A dependable open-source delivery system needs much more than a green test
job. It must:

- take in branches and review outside work;
- keep documentation honest;
- repair actionable failures without weakening gates;
- merge through protected branches and derive versions;
- publish to the correct registry, and create releases and packages;
- deploy documentation that people can find;
- preserve provenance, the record of where each change came from;
- recover safely when a trusted post-merge job fails.

`vibey-gh` installs that complete path as one portable, auditable contract.

Use it when you want `develop` to be the integration channel and `main` to be production. Every
move between them is then reproducible and checked against policy.

## Requirements

You need these to start:

- Python 3.12 or newer, Git, and the GitHub CLI (`gh`).
- A GitHub repository with Actions enabled and Pages configured for Actions deployments.

**For the default review**, you also need:

- a self-hosted runner that carries the `[pr_automation.fallback] runner_label` (default
  `vibey-local`), with a local Ollama-compatible model;
- a fresh sovereign heartbeat, the signal that says the runner is alive. Set both up with
  `vibey-gh runner install` and `vibey-gh heartbeat install`.

Without a runner, no automated review runs, and the review gate says a person is needed.

**For the paid jobs only**, you need a paid model key. It goes in the repository secret named by
`[ai] auth_secret` (default `ANTHROPIC_API_KEY`). These jobs call the pinned Claude Code Action:

- documentation maintenance (`[documentation] ai_maintenance`, on by default);
- the issue solver (`[issue_automation] enabled`, on by default);
- release repair and comment conversations;
- PR review, repair and conflict resolution. These use the key only when `[pr_automation]
  paid_review`, `paid_repair` or `paid_conflict_resolution` declares that paid use. By default none
  does (sub-doctrine 8.b).

**In some repositories**, you also need:

- `AUTOMERGE_TOKEN`, when the default Actions token cannot merge or manage repository settings;
- PyPI and TestPyPI trusted-publishing environments, when Python publication is enabled.

`vibey-gh`'s own code has no third-party runtime dependencies. Tools that only the workflows use
are pinned to immutable action revisions and run in GitHub-hosted jobs.

## Quick start

1. On a topic branch, install the package and render the managed files:

   ```bash
   # vibey-gh ships inside vibey-engine (vibey ADR-0037)
   pip install vibey-engine
   vibey-gh install
   ```

2. On GitHub, declare the forge in `.vibey-gh.toml`, because the default kind is `forgejo`
   (see [Forges](#forges)):

   ```toml
   [platform]
   kind = "github"
   ```

3. Commit the generated hooks, workflows, assets and configuration.
4. Configure the required secrets and publishing environments.
5. Verify the complete installation:

   ```bash
   vibey-gh check --ci
   git status --short
   ```

6. Push the topic branch.

Branch intake then creates a draft PR, and exact-head scans decide when it is stable. The event
chain handles review, repair, merge, promotion, publication, docs, tagging, GitHub Release creation
and repository-profile reconciliation.

### Adoption checklist

1. Create or confirm permanent `develop` and `main` branches.
2. Install `vibey-gh` on a topic branch. Review every generated file before committing.
3. Write your own `CI` and `Release` workflows with those exact names. `install` does not render
   them, and the rest of this checklist assumes they exist.
   [What gets installed](#what-gets-installed) describes what `Release` must do.
4. Decide who reviews, and set up that lane (see below).
5. Add `AUTOMERGE_TOKEN` if the default Actions token cannot merge through your ruleset, update
   repository settings, or create the required pull requests.
6. In **Settings → Actions → General**, grant read/write workflow permissions. Allow Actions to
   create and approve pull requests.
7. Configure GitHub Pages to deploy from **GitHub Actions**.
8. If this is a Python package, configure `testpypi` and `pypi` trusted-publishing environments.
   `develop` is the preview channel, and `main` is production.
9. Configure the branch ruleset. Require your ordinary scans plus both `PR evaluate / gate` and
   `PR review / gate`. Do not use a rule that deletes `develop` automatically after a promotion
   merge.
10. Run `vibey-gh check --ci`, inspect `git diff`, commit the generated assets, and push.
11. Confirm that the first branch creates one draft PR. Confirm that the exact-head gate controls
    its merge, and that an older workflow result does not.

**Step 4 in detail: who reviews.**

- *Sovereign review (the default).* Stand up the self-hosted runner and its heartbeat with
  `vibey-gh runner install` and `vibey-gh heartbeat install`.
- *A paid lane.* If you declare one (`[pr_automation] paid_review`, `paid_repair`,
  `paid_conflict_resolution`), add the secret that `[ai] auth_secret` names (default
  `ANTHROPIC_API_KEY`).
- *Documentation maintenance and the issue solver.* Both are on by default and need the same
  secret.

Add the secret at repository level, because environment-only secrets are not available to those
jobs. Turn off what you will not pay for with `[documentation] ai_maintenance = false` and
`[issue_automation] enabled = false`.

### What gets installed

`vibey-gh install` manages three things:

- `.githooks/`;
- selected files under `.github/workflows/`;
- the release-site assets used by the dual-channel Pages deployment.

It also points `core.hooksPath` at the hooks it writes.

**Your existing hooks are kept.** A hook you already have is moved to `<hook>.local` and chained,
never discarded, because adopting this tool should not drop checks that somebody needed. When that
hook refuses, the managed hook exits with its status, so the commit or push is refused too.

**Managed workflow files are replaced** when their rendered source changes. To opt out of a
workflow, use `[install].workflows`. Do not edit a generated copy, because the next installation
overwrites it.

**The package they install.** Every managed workflow runs `pip install vibey-engine`. That is the
distribution that carries `vibey-gh`, and `[install] fallback_package` names it. By default the
install floats on the latest published release. To hold it at one version, see
[Pinning the tooling version](#pinning-the-tooling-version).

**The changelog merge driver.** `install` also declares `CHANGELOG.md merge=union` in
`.gitattributes`. Every branch appends to the same changelog section. Without the driver, each merge
strands every other open branch on a conflict that carries no information and needs fixing by hand.
The union driver keeps both sides.

The driver takes effect only from the branch being merged *into*. It has to reach the integration
branch before later topic branches benefit. An existing `.gitattributes` is appended to, never
rewritten.

#### The two workflows you write yourself

`install` does **not** render `CI` or `Release` workflows. Every repository builds, tests and
publishes differently, so these two stay hand-written on purpose. Their names matter, because other
workflows watch for a `workflow_run` with exactly that name:

| Watched name | Watched by |
|---|---|
| `CI` | `release-repair.yml` |
| `Release` | `github-release.yml`, `release-surfaces.yml` and `release-repair.yml` |

Your `Release` workflow must:

1. run on `develop` and `main`;
2. derive and apply the version with `vibey-gh version --apply`, or an equivalent explicit
   `--dev`/`--since` invocation;
3. build the package;
4. publish it through the `testpypi` environment (from `develop`) and the `pypi` environment (from
   `main`), as listed in [Requirements](#requirements).

If you skip or misname either workflow, nothing turns red. The installer, gate and docs all stay
green, while these never start: GitHub Release creation, release surfaces, repository-profile
reconciliation and release repair.

### What happens after a push

```text
topic branch push
      │
      ▼
one reusable draft PR
      │
      ▼
all configured scans settle for the exact head SHA
      │
      ├── actionable failure ──► bounded AI repair ──► new SHA ──► rescan
      ├── conflict ────────────► guarded conflict repair ────────► rescan
      ├── operator-only issue ─► explicit blocked state and required action
      └── green ───────────────► semantic docs review (+ outside-author code review)
                                      │
                                      ├── findings ─► bounded repair ─► rescan + rereview
                                      └── pass ─────► exact-head gate
                                                            │
                                                            ▼
                                            squash merge to develop
                                                            │
                                                            ▼
                                             promotion PR to main
                                                            │
                                                            ▼
                                             rebase merge + release
```

**With the defaults, some of these paths stop and wait.** The diagram shows every path a repository
can switch on. The AI repair and conflict-repair paths run only where a repair lane is declared:
`paid_repair`, `paid_conflict_resolution` or `[pr_automation.sovereign_repair]`. Otherwise they wait
for a person, and the sovereign lane does the review. See
[Who reviews, repairs and resolves conflicts](#who-reviews-repairs-and-resolves-conflicts).

**Every new commit starts again.** It invalidates earlier evidence, and evaluation begins for the
new SHA.

**Repairs are limited.** The default budget is three attempts for each contributor lineage. A
*lineage* is the run of automated work that follows one human commit.

The budget covers every automated repair on it: failing scans, merge conflicts and review findings.
Trusted and outside authors get the same budget. A bot's repair commit does not reset it, but a new
human commit does.

An eligible issue joins this path at the top, once automation has produced the branch itself:

```text
issue published
      │
      ▼
eligibility policy (author trust, labels, budget, content fingerprint)
      │
      ├── ineligible ──► skipped or blocked, with a stated reason
      └── eligible ────► one bounded solution attempt on a namespaced branch
                                      │
                                      ▼
                       one commit + one linked PR that closes the issue
```

### Your first successful run

On a healthy installation you should see, in order:

1. a draft PR for the topic branch;
2. ordinary CI, provenance, security, API-drift and documentation scans;
3. an exact-head semantic documentation verdict, even for a trusted author;
4. an outside-author code review, when it applies;
5. a successful `PR evaluate / gate` (scans) and `PR review / gate` (exact-head review), both
   attached to the current SHA;
6. a squash merge into `develop`;
7. a TestPyPI development release and a Preview documentation update;
8. a `develop → main` promotion PR;
9. a rebase merge into `main`, followed by PyPI, the tag, the GitHub Release, GHCR, Production
   documentation and repository-profile verification.

No single repository must enable every publishing surface. Disable or omit workflows that do not fit
yours, then keep the remaining contract explicit and testable.

## Architecture

`vibey-gh` has four layers:

1. Configuration value objects describe the state you want.
2. Deterministic evaluators judge versions, PRs, documentation and interface parity.
3. CLI adapters call those policies.
4. Rendered workflows provide the privileged GitHub edge.

The managed templates are the source of truth. Dogfood tests require this repository's installed
copies to match them. Every decision is tied to an exact commit SHA, and stale workflow events are
ignored.

For more, see [Architecture](architecture.md), [Workflows](workflows.md) and the
[Threat model](threat-model.md).

### Forges

A *forge* is the service that hosts your repository. The managed workflows are GitHub Actions. The
commands reach the forge through an adapter, and there are four: Forgejo, GitHub, GitLab and
Bitbucket (`src/vibey/infrastructure/gh/services/*_forge.py`). `[platform] kind` selects one:

```toml
[platform]
# forgejo (default), github, gitlab or bitbucket
kind = "forgejo"
# empty: the adapter's own default
# (forgejo.local for forgejo)
host = ""
# owner/name; empty reads origin's URL
repository = ""
# the NAME of the environment variable holding the token
token_env = ""
```

**On GitHub, set `kind = "github"`.** The default kind is `forgejo`, the sovereign self-hosted
forge. `github`, `gitlab` and `bitbucket` are declared-only, which means you must name them. If you
leave `kind` out, most commands use the Forgejo adapter. The merge train and `promote` are among them.
`vibey-gh doctor` warns when your `origin` is on a hosted forge and no kind is declared.

Some limits apply:

- Reading workflow runs and discussions works on GitHub only. Another declared forge is refused by
  name.
- `forge-snapshot` takes its own `--forge`.
- A kind without an adapter is refused rather than half-honoured (`PlatformConfig` in
  `src/vibey/infrastructure/gh/services/platform_config.py`).
- A declared `kind = "forgejo"` moves the managed workflows to `.forgejo/workflows` and renders only
  the ones ported so far. See [`[platform]`](configuration.md#platform).

## Security model

Privileged jobs treat PR content, logs, model output and repository instructions as untrusted. They
inspect or edit constrained files. They never execute contributor-controlled package managers,
tests, builds or scripts while write credentials are present. Ordinary PR CI validates the commits
that result.

**Permanent branches.** Managed automation never sends a deletion refspec for `main` or `develop`.
GitHub's automatic branch deletion stays disabled, because `develop` is itself the head of
production promotion PRs. See [SECURITY.md](../../SECURITY.md).

**Concurrent updates.** Repair and conflict publication recheck the PR's exact head immediately
before committing. They check again after any non-fast-forward push rejection. If a person or bot
updated the branch meanwhile, the automation's own result is discarded as a stale no-op. It is not
force-pushed over their work, and it consumes no repair attempt.

A stale checkout never changes a permanent branch. That includes a promotion, where `develop` or
`main` is itself the PR head. See [security.md](security.md).

**Issue text.** Issue text is contributor-controlled input to a privileged job. Issue automation is
therefore opt-in for outside authors, and it reads every issue through a bounded briefing file that
a trusted step writes.

- The agent has no shell, no network and no Git tool. It edits files under a base-branch checkout.
- One trusted publisher pushes a single non-empty source refspec. The target is a namespaced branch,
  validated against the configured permanent branches.
- Nothing derived from an issue reaches a shell command or a workflow expression.
- Issue text does reach the branch name, but only as a regex-sanitized slug of the title. The slug
  is stripped to `[a-z0-9-]+` and its length is capped.

**History rewriting.** Privileged jobs may rewrite history in one case: Conventional Commits
self-healing. Only a linear topic branch in the same repository may be normalized, and it is pushed
with an exact-head `--force-with-lease`. Forks, stale heads, merge commits, `develop` and `main`
fail closed. That job never executes contributor-controlled code.

**Webhooks.** Webhook delivery IDs are claimed atomically in a persistent local state directory. A
replay is therefore still rejected after a CLI process restarts, or when several receivers run at
once. Deployments must:

- place `VIBEY_GH_WEBHOOK_STATE_DIR` on durable, access-controlled storage;
- keep the raw request bytes for HMAC verification.

See [the CLI and adapter reference](cli.md).

**The self-hosted runner.** The local-model review and triage run on a self-hosted runner. GitHub
itself warns against exposing one to public-repository pull requests, so the lane is limited:

- It is on by default (sub-doctrine 8.a) but scheduled only while the sovereign heartbeat is fresh.
  A repository that never stands a runner up never offers it work.
- `trusted_only` (default `true`) keeps fork PRs off that runner entirely.
- The job holds only `contents: read`. It has no secret, and no token that can push, merge or
  change the repository.
- Trusted steps use `gh`/`git` to assemble the diff or issue text. Only the local model's own
  execution is confined to the loopback inference port. It has no shell, `gh` or network access of
  its own.

See the [Threat model](threat-model.md) for the full boundary.

## Commands

You will use these most:

```bash
vibey-gh install         # render the hooks and workflows
vibey-gh check --ci      # is the installation intact?
vibey-gh doctor          # will the automation work here?
vibey-gh merge-train --dry-run
vibey-gh promote --dry-run
```

`vibey-gh --help` lists 71 subcommands, and the tables below group them by task. Run
`vibey-gh <command> --help`, or read [cli.md](cli.md), for every argument.

### Install and check a repository

| Command | What it does |
|---|---|
| `vibey-gh check [--apply] [--commits RANGE] [--ci]` | Verify the installation, fingerprints and commits. |
| `vibey-gh install` | Render workflows, install and chain hooks, install release-site assets. |
| `vibey-gh setup [--postgres] [--skip-doctor] [--check]` | Take a fresh clone to a working contributor environment. |
| `vibey-gh doctor` | Say offline whether the automation will work here. |
| `vibey-gh tidy [--apply] [--ci]` | Survey technical clutter (9.a); `--apply` removes the lossless classes. |
| `vibey-gh sdk\|api\|mcp\|webhook CAPABILITY` | Invoke the same capability through another public surface. |

**`check`** verifies installed assets, file fingerprints, commit trailers, traceable branch logging,
documentation, marketplace structure and interface parity. `--apply` adds a missing source header
and collapses a header duplicated within a file.

**`setup`** is one command that is safe to run again. It works in this order:

1. sync the environment;
2. install the pre-commit framework's three hook types, then run `install` (the order that works);
3. check that PostgreSQL can be reached;
4. run `vibey doctor` (advisory).

`setup --check` changes and runs nothing. `setup` never overwrites a `core.hooksPath` it did not
set. It never creates a PostgreSQL role, password or `~/.pgpass`.

`check` (without `--ci`) names a clone whose framework hooks are missing. `check --quiet`, which the
pre-push hook runs, does not. A missing framework hook is therefore a warning, never a refused push.

**`doctor`** is an offline adoption preflight. It reads `.vibey-gh.toml`, `pyproject.toml` and
`.github/workflows/` on disk, with no network, no credentials and no execution. It catches:

- a config key silently ignored in the wrong section;
- a merge train stuck forever because no gate workflow is installed;
- a ruff rule that fails every stamped file;
- contending Pages deployers;
- superseded fingerprint headers.

### Write commits and versions

| Command | What it does |
|---|---|
| `vibey-gh version [--since REF] [--dev BUILD] [--apply] [--explain]` | Derive, explain, print or apply the next release version. |
| `vibey-gh trailer` / `trailer-key` | Print the provenance trailer, or its key, for scripts. |
| `vibey-gh conventional-message [--file COMMIT_EDITMSG]` | Normalize one commit message to Conventional Commits. |
| `conventional-check --commits BASE..HEAD` | Audit every subject in a range against Conventional Commits. |
| `vibey-gh provenance-message [--file FILE]` | Normalize a commit subject and add the provenance trailer. |
| `vibey-gh provenance-check --commits RANGE` | Verify provenance trailers in a commit range. |
| `vibey-gh skip-marker-check --commits BASE..HEAD` | Refuse a GitHub skip marker in commits, title or body. |
| `vibey-gh changelog assemble\|ensure-label\|check` | Fold changelog fragments in, or check a pull request's. |
| `vibey-gh flatten [--onto REF] [--push] [--orphan-comments] [--dry-run]` | Rewrite the current branch as one commit on its base. |

**`flatten`** fixes a branch that the provenance or Conventional Commits gate refuses and
`check --apply` cannot repair.

- It builds the commit from the branch's existing tree, so content cannot change. It normalizes the
  subject and derives the trailers again.
- It carries co-authors, breaking changes and issue-closing keywords from the whole range, because
  nothing derives those again.
- It refuses a branch whose open pull request has unresolved review threads. The force-push would
  detach every thread from the code it was about. `--orphan-comments` proceeds anyway.
- A forge that cannot be asked is reported as unchecked rather than as clean.

### Review and merge pull requests

| Command | What it does |
|---|---|
| `vibey-gh merge-train [--pr N] [--method METHOD] [--dry-run]` | Judge one or all PRs; merge only policy-ready exact heads. |
| `vibey-gh pr-automation evaluate --pr N --head-sha SHA` | Return the structured decision for one exact PR head. |
| `vibey-gh pr-automation ready-draft --pr N --head-sha SHA` | Mark a stable exact draft head ready, without racing newer commits. |
| `vibey-gh pr-automation record-review` / `record-repair` | Save the lineage state that retries and gating use. |
| `vibey-gh pr-automation repair-budget` | Report how many repair attempts a pull request has left. |
| `vibey-gh pr-automation combine` | Compose one review verdict from the lanes that answered. |
| `vibey-gh pr-automation mirror-fork --pr N` | Preserve a fork's head in a linked repository-owned replacement PR. |
| `vibey-gh pr-automation self-heal [--pr N]` | Refill a spent repair budget, a bounded number of times. |
| `vibey-gh pr-automation ensure-labels` | Create the automation's operational labels; safe to repeat. |
| `vibey-gh conversation evaluate\|context\|reply\|record-response` | Decide, brief, answer and budget one comment-driven interaction. |
| `vibey-gh reconcile-branches [--dry-run]` | Rebase, close or leave each branch stranded by a realign. |

`mirror-fork` is for a fork whose repair needs write access. `self-heal` is itself bounded, so a
permanent failure still stops.

### Turn issues into pull requests

| Command | What it does |
|---|---|
| `vibey-gh issue-automation evaluate --issue N` | Return the decision for one issue, including its solution branch. |
| `vibey-gh issue-automation context --issue N [--output FILE]` | Render one issue as a bounded, explicitly untrusted briefing. |
| `vibey-gh issue-automation record-solution --issue N --input JSON` | Save the attempt lineage that a retry and its budget use. |
| `vibey-gh issue-automation list-eligible` | List every open issue a recovery sweep should dispatch. |
| `vibey-gh issue-automation ensure-labels` | Create the issue automation's labels; safe to repeat. |
| `vibey-gh issue-triage sweep\|bump\|unbump\|ensure-labels` | Classify and order all open issues. |
| `vibey-gh local-triage [--issue FILE]` | Triage an issue with the local model. |
| `vibey-gh tracking-issue raise\|resolve` | Open, update or close the issue that tracks a condition. |

`local-triage` runs when the primary paid solver produces nothing. It always marks the result
`needs_human`.

### Promote and release

| Command | What it does |
|---|---|
| `vibey-gh promote [--no-wait \| --wait] [--method rebase\|squash\|merge] [--dry-run] [--admin-fallback]` | Open or refresh the `develop → main` promotion PR. |
| `vibey-gh github-release --target SHA [--version VERSION]` | Create or reuse an immutable tag and GitHub Release. |
| `vibey-gh realign` | Align identical `develop` and `main` trees after a rebase merge. |
| `vibey-gh rulesets [--dry-run] [--check]` | Reconcile both branch rulesets from `[rulesets]`. |
| `vibey-gh report-superseded --index pypi\|testpypi --project NAME --version VERSION` | Report the prior releases that a published version supersedes. |
| `vibey-gh release-surface-check` | Fail unless a built channel site holds one paper and one book. |
| `vibey-gh branch-health --run-id ID` | Keep the tracking issue for a red permanent branch. |
| `vibey-gh announce --channel C --branch B --sha SHA [--dry-run]` | Post a docs channel's concise changelog to the Discord webhook. |

- **`promote`**: `--no-wait` is the default. It opens the PR, or refreshes the title and body of
  the open one. The event chain then finishes the work. `--wait` is the legacy synchronous mode.
  `--admin-fallback` (with `--wait`) is for a person at the keyboard, never unattended.
- **`github-release`** works on one exact production SHA.
- **`realign`** never discards work.
- **`rulesets --check`** is read-only. It exits 1 when any live ruleset differs from the
  declaration.
- **`report-superseded`** never yanks anything itself, because PyPI has no yank API. Add
  `--governance-since REF` to evaluate Article V.4: a ratified governance change names every previous
  release, with zero exceptions.

### Run the local review lane

| Command | What it does |
|---|---|
| `vibey-gh runner install\|check\|cleanup\|uninstall` | Stand up the review runner from `[runners]`, check it or remove it. |
| `vibey-gh heartbeat install\|status\|uninstall` | Stand up the heartbeat's timer, report on it or remove it. |
| `vibey-gh sovereign [--beat] [--host]` | Publish or read the local runner's heartbeat (8.a). |
| `vibey-gh push-scope` | Say whether a push carries only the declared heartbeat. |
| `vibey-gh local-review [--diff FILE]` | Review a diff with a local Ollama-compatible model. |
| `vibey-gh review-canary check\|show\|run\|merge\|plan\|render\|status` | Measure the review against planted defects and controls. |
| `vibey-gh review-outcomes [--runs N] [--json]` | Tabulate why recent review runs did or did not decide. |
| `vibey-gh review-timings PATH... [--json]` | Report the model's observed rates and timeouts. |
| `vibey-gh fit [--model M]` | The fit calculus: measure model and machine, project the fit. |
| `vibey-gh slots corpus\|allowed\|calibrate` | Measure how many runs of one model fit this device. |

- **`local-review`** has three uses. It is the sovereign lane's diff half, or the fallback when a
  declared paid review returns no verdict. With `--scope full` and no paid review declared, it is
  the whole review. See `[pr_automation.fallback]`.
- **`push-scope`** reads pre-push refs on stdin.
- **`review-outcomes`** and **`review-timings`** are read-only. `review-timings` reads local-review
  outcome records and suggests deadline rates.
- **`slots`** counts runs that fit at once (8.c, 8.j). It measures each device separately.

### Run tests and CI

| Command | What it does |
|---|---|
| `vibey-gh test-impact build\|select [--base B] [--json]` | Build the affected-tests map, or select the tests for a diff. |
| `vibey-gh cover-changed [--base B] [--files F…] [--json]` | Report the changed lines and branches that no test covers. |
| `vibey-gh gates level\|list` | Show the gate level an event earns, and what each runs. |
| `vibey-gh ci-areas [--base B] [--head H]` | Turn a diff into CI areas, a tier and matrices. |
| `vibey-gh ci-matrix --job JOB [--tier pr\|full]` | Print the rows of one CI matrix job. |
| `vibey-gh ci-nightly last-green\|report` | Track the nightly full CI run. |
| `vibey-gh pin-actions [--apply \| --refresh \| --check-stale]` | Pin every GitHub Actions `uses:` to a commit SHA. |
| `vibey-gh advisory-check` | Fail on npm advisories at `[advisories] audit_level`. |

- **`test-impact build`** writes the map from one instrumented run to `.vibey/test-impact.json`, a
  gitignored cache. `select` prints the pytest selection for a diff. Any doubt selects `FULL`, and
  the reasons are named.
- **`cover-changed`** runs the selected tests with branch coverage. It exits 1 if anything that
  changed is not covered.
- **`ci-matrix`** reads the declared map.
- **`ci-nightly`** keeps the last-green watermark and the red tracking issue.
- **`pin-actions`** keeps the tag as a comment.
- **`advisory-check`** leaves out the declared exceptions.

### Read, back up and restore a forge

| Command | What it does |
|---|---|
| `vibey-gh forge` | Run one forge operation from a pipeline step. |
| `vibey-gh forge-snapshot [--forge github\|gitlab\|forgejo\|bitbucket] [--out DIR]` | Capture a forge into hash-chained JSONL, read-only. |
| `vibey-gh forge-state DIR --as-of T (--issue N \| --class C)` | Read one object's state from a snapshot, at a moment. |
| `vibey-gh forge-replay DIR [--apply --repo R --out DIR]` | Restore a snapshot into an empty Forgejo repository. |

- **`forge`** covers change requests, issues, labels, workflow runs, releases and more.
- **`forge-snapshot`** captures issues, change requests, reviews, releases and more.
- **`forge-replay`** restores labels, milestones, tags, releases, issues, change requests, comments
  and reviews. It then compares what comes back.

### Publish the docs, book and paper

| Command | What it does |
|---|---|
| `vibey-gh paper --author NAME` | Render docs/paper.md, the research paper, as an IEEEtran LaTeX document. |
| `vibey-gh paper-figures (--emit DIR \| --inline FILE)` | Emit the paper's figures as TeX, or inline their SVG. |
| `vibey-gh book --site-dir site --title T --author A` | Export the built docs site as a publishable book. |
| `vibey-gh corpus-index [--check]` | Build the governance corpus index, chunked, hashed and deterministic. |
| `vibey-gh marketplace [--check]` | Render the root Claude Code marketplace from the workspace members (ADR-0034). |

- **`paper`** output is one TeX compile away from a PDF shaped for journal submission.
- **`book`** writes an EPUB 3.0 and a KDP print-ready HTML, with chapters in nav order.
- **`corpus-index --check`** is CI Gate 0 in this monorepo.

### Estimate a run before you start it

| Command | What it does |
|---|---|
| `vibey-gh estimate --operation OP [--json]` | Estimate feasibility, duration, cost and distance from peak. |
| `vibey-gh estimate --operation STAGE --record-run RUN [--base-seconds S]` | Keep the prediction, with the state it was made from. |
| `vibey-gh run-stage --run RUN --stage STAGE -- COMMAND` | Run one predicted stage and record its exit code. |
| `vibey-gh grade-run --run RUN (--completed \| --failed-at STAGE) --source TEXT [--seconds S]` | Record what the run did, and grade the prediction. |
| `vibey-gh forecast [--limit N] [--json] [--strict]` | Estimate remaining delivery time and all billing-system usage. |

`estimate` covers feasibility along the whole pipeline. It says "unknown" where nothing was
measured. With `run-stage`, the first failing stage grades the run, and so do all stages passing in
order. `forecast` publishes the track record.

### Keep work moving on your own machine

Read each command's limits below before you turn it on.

| Command | What it does |
|---|---|
| `vibey-gh local-authority --once` | Push green local branches to their remotes. |
| `vibey-gh failover --once` | Move the operator seat to a healthy local agent. |
| `vibey-gh sabbath status\|register-lane\|resume` | Manage the Sabbath window on this host (sub-doctrine 8.i). |
| `vibey-gh approve-check PR [--head SHA] [--approve]` | Exit 0 only if every `[unattended_approval]` condition holds. |
| `vibey-gh approver-run [--dry-run]` | Judge every open PR and start the delegated approver. |

- **`local-authority`** is the capped-lane sync loop, for when local is the source of truth. Drop
  `--once` for the daemon form.
- **`failover`** acts when the paid lane is down. The seat moves to the first healthy local agent
  (gptossloop by default) and moves back on recovery. You configure it per machine in
  `~/.config/vibey-gh/failover.toml`. It is off until enabled. Drop `--once` for the daemon form.
- **`approver-run`** starts the approver only for pull requests that the grant admits.

## How each part works

This section explains each part of the path in detail: provenance, diagnostics, versions, the merge
train, review and repair, issues, promotion, and realignment.

### Provenance, enforced in two places

Every code change carries a fingerprint: a short text that says where it came from. Source files get
a header comment. **Every commit gets a Conventional Commit subject and a trailer**, a labelled line
at the end of its message.

The trailer makes the rule complete. A change to a Markdown file or a JSON manifest still arrives as
a commit, so the commit is fingerprinted even when the file cannot be.

```bash
# are the hooks installed and the fingerprints intact?
vibey-gh check
# add missing file headers and dedupe a repeated header
vibey-gh check --apply
# and every commit trailer in a range
vibey-gh check --commits main..HEAD
```

The rule is enforced twice:

- **On your machine.** The local hook normalizes the subject, then appends provenance. The
  `pre-push` hook refuses the push if either half is missing, to any branch, local or remote.
- **In CI.** CI audits the complete PR range and applies the same rule server-side.

`git push --no-verify` still works, because a hook that cannot be bypassed in an emergency gets
uninstalled instead. Skipping it locally only defers the failure to CI.

### Branch diagnostics for debugging a run

Turn this on only when you are diagnosing a run. Normal commands stay quiet.

```bash
VIBEY_GH_DEBUG=1 vibey-gh check

VIBEY_GH_DEBUG=1 \
VIBEY_GH_DEBUG_LOG=.vibey-gh/branch-trace.jsonl \
  vibey-gh merge-train
```

The output is a JSONL stream. It records each branch evaluation. When CPython exposes the successor,
it also records whether the branch was taken or fell through. Every event includes:

- a schema version, trace ID and monotonic sequence;
- UTC and monotonic timestamps, PID and thread ID;
- source, function, line, and bytecode offset/opcode/target;
- GitHub run/attempt/SHA correlation;
- the previous event's hash and its own SHA-256 hash.

The hashes form an ordered, tamper-evident chain that you can join back to a CI invocation. Set
`VIBEY_GH_TRACE_ID` to carry an existing correlation ID. Otherwise a UUID is generated.

**It records control-flow metadata only.** It never records locals, arguments, return values,
exception messages, environment values or secrets.

**It traces `vibey-gh` itself.** `VIBEY_GH_DEBUG` instruments only the tool's own installed package
(`vibey.infrastructure.gh`), not your project's source tree. A project that embeds the tracer can
scope it to its own code by calling this directly:

```python
from vibey.infrastructure.gh.services.branch_tracer import (
    BranchTracer,
)

BranchTracer.enable(roots=(your_package_dir,))
```

`vibey-gh check` also compiles every configured Python source, whether or not tracing is on. Every
control-flow opcode in it must be one that the package-wide branch tracer supports.

### Versions derived from what changed

The version comes from what changed, so nobody has to remember to raise it.

```bash
# what should this release be?
vibey-gh version --since origin/main --explain
# write it to every version file
vibey-gh version --since origin/main --apply
# <release>.dev<n> for a TestPyPI build
vibey-gh version --dev "$GITHUB_RUN_NUMBER"
```

| What changed | Bump |
|---|---|
| a `content_path` | **minor**: users receive something new |
| only a `code_path` | **patch**: an internal fix |
| neither | **none**: docs and CI do not reach an installed user |
| the version already moved | **none**: a deliberate bump is never doubled |

`none` is a legitimate answer.

This has to be automatic, because a version kept by hand fails silently. A PyPI upload with
`skip-existing` turns an unbumped release into a green run that publishes nothing, with no warning
anywhere.

Version files may be:

- **Python**: `__version__ = "..."`;
- **JSON**: a `version` key, at the top level or under `metadata`;
- **TOML**: the `[project]` table, and only that table. `pyproject.toml` has other tables with a
  `version` key, and bumping the wrong one is worse than not bumping.

### The merge train

```bash
vibey-gh merge-train --dry-run
vibey-gh merge-train --method squash
```

Normally you run neither. The PR-review gate dispatches `vibey-gh merge-train --pr NUMBER` as soon
as the exact current head is green. The weekly and manual modes remain as recovery backstops.

A pull request is ready when all of these are true:

- it is open, current with its target and conflict-free;
- it is green and free of requested changes;
- it carries successful exact-head `PR evaluate / gate` and `PR review / gate` checks, when an
  outside-author review is required.

**The train admits no stranger.** The trusted authors are the owner and the names in
`[merge_train] trusted_authors`. Anyone else's pull request is never merged unattended, even with
green gates or an approval. It is labelled, reported "needs a human merge", and waits for a person.
That includes Dependabot, because a dependency bump that lands unreviewed overnight is the plainest
supply-chain risk (ADR-0053).

**The train does not route around a gate.** If GitHub refuses a merge (for example with
`REVIEW_REQUIRED`), the train reports "needs a human merge" and the pass continues.
`--admin-fallback` retries that merge with `gh pr merge --admin`. A person decides that for one run.
It is never a configuration default, and CI never passes it.

**Merged topic branches are deleted.** After a successful merge, the train deletes the merged topic
branch. It never deletes a permanent branch or a fork's branch.

**Who reviews after the scans pass** depends on what the repository declares:

- With no paid review declared (the default), the sovereign lane reviews a trusted author's
  same-repository pull request in full. An outside author's or a fork's pull request is told plainly
  that it needs a human review.
- With `[pr_automation] paid_review = true`, outside authors receive a fresh structured paid review.

Findings enter the same bounded repair loop as failed scans when a repair is declared. Otherwise
they wait for a person.

Forks are never changed with privileged credentials. When a fork needs edits, automation preserves
its exact head in a linked repository-owned replacement PR.

### PR review and repair automation

**Opening the draft.** `branch-intake.yml` opens exactly one draft PR when a new same-repository
topic branch is first pushed. Later pushes reuse it. It ignores the integration branch, the release
branch, and automation-owned fork repair branches.

**Leaving draft.** Once the configured scans for the exact draft head are complete and green, PR
automation marks it ready. It then continues through review, repair, gating and the merge train.
Pending, failing, stale, conflicting, closed and fork draft heads are no-ops, so they are never
promoted too early.

**A conflicted draft does not wait.** A draft with conflicts can never become ready, because
promotion requires a clean merge. Conflicts are therefore classified before draft status; leaving
them to `ready_draft` would strand the PR forever. Same-repository conflicted drafts go straight to
conflict resolution. Fork drafts still wait, since their conflict path closes the contributor's pull
request.

**Two files, two gates.**

| File | What it does | Gate it publishes |
|---|---|---|
| `pr-evaluate.yml` | Rereads all current-head checks after each configured scan | `PR evaluate / gate` |
| `pr-review.yml` | Runs the structured exact-head review | `PR review / gate` |

When the scans settle, `pr-evaluate.yml` dispatches `pr-review.yml`. The second gate dispatches the
merge train. Together the pair:

- waits for pending scans;
- separates cancelled infrastructure from actionable failures;
- allows at most three repair commits per contributor lineage.

**The budget also limits review.** Every author's exact head is reviewed, so the same budget bounds
the cycle of review and repair. Once it is spent, the next evaluation blocks instead of dispatching
another review. A new contributor commit starts a new lineage. Bot repair pushes do not reset the
counter.

**Conflict resolution.** A conflicting same-repository PR enters a bounded job instead of failing
permanently. The job:

1. works out Git's exact set of unresolved paths, without executing repository code;
2. gives the constrained agent read/search/edit access only;
3. rejects edits outside that set;
4. rechecks the head SHA;
5. publishes one ordinary, non-force resolution commit.

Fork conflicts continue through the repository-owned replacement PR. Conflict attempts share the
three-attempt repair budget, so an ambiguous merge cannot loop forever.

#### Who reviews, repairs and resolves conflicts

By default, only the sovereign lane is on. Everything else is something you declare in
`.vibey-gh.toml`:

| Setting | Default | What it turns on |
|---|---|---|
| nothing (`paid_review = false`) | yes | Review by a local model |
| `[pr_automation] paid_review = true` | no | Review by the paid model |
| `[pr_automation] paid_repair = true` | no | Repair by the paid model |
| `[pr_automation] paid_conflict_resolution = true` | no | Conflict resolution by the paid model |
| `[pr_automation.sovereign_repair] enabled = true` | no | Repair by an open-weights model |

- **Nothing declared.** The sovereign lane is a local Ollama-compatible model on the self-hosted
  runner, run through `vibey-gh local-review`. It answers the whole review for a trusted author's
  same-repository pull request while its heartbeat is fresh.

  Any other pull request gets no automated review, and the gate says why in words. That covers an
  outside author, a fork, and a lane that is off or not ready.
- **`paid_review`.** The pinned Claude Code Action reviews. For a trusted author, the sovereign lane
  carries the half that can be judged from the diff. For anyone else, its verdict is held in reserve
  as the fallback.
- **`paid_repair`.** Failing scans and review findings are handed to the paid model, which edits the
  branch. Undeclared, the repair job is never scheduled, and the gate says a person is needed.
- **`paid_conflict_resolution`.** A merge conflict is handed to the paid model. Undeclared, a person
  resolves it.
- **`sovereign_repair`.** A failing review is handed to `gptossloop` on a GitHub-hosted runner, with
  a declared open-weights model (default `gpt-oss:20b`). No paid counterparty is reached. It does
  not run while `paid_repair` is on.

**Setting up a paid lane.** Add the secret that `[ai] auth_secret` names (default
`ANTHROPIC_API_KEY`). `AUTOMERGE_TOKEN` is required where the default Actions token cannot push or
merge through the repository ruleset. Installation does not create either secret.

**What the paid agent may touch.** The paid paths use the immutable-pinned Claude Code Action with
selected `vibey-skills`. The privileged jobs may inspect source and CI logs. They may not execute
contributor package managers, tests, builds, scripts or binaries. Ordinary PR CI validates every
repair push.

**How a repair is pushed.** The agent has no Git tool that changes anything. One trusted publisher
may push a non-empty source (`HEAD:refs/heads/<exact-pr-branch>`), and only to the exact PR branch.
This permits forward updates to `develop` or `main` when either is the PR head. It also makes a Git
deletion refspec (`:branch`) structurally impossible.

Managed merges update `develop` and `main` automatically. No managed command deletes either one,
whether by `--delete`, `--delete-branch`, an empty-source refspec or a branch-deletion API.

#### The sovereign lane as a fallback

`[pr_automation.fallback]` (on by default) is the sovereign lane's own table. With no paid review
declared, the lane is the reviewer. With a paid review declared, it is one more line of defence
before that gate fails.

If the paid review returns no verdict at all, a `review-fallback` job sends the diff to a local
Ollama model. The job runs `vibey-gh local-review` on a self-hosted runner that carries the
`[pr_automation.fallback] runner_label` label (default `vibey-local`). It never runs for a fork PR
unless `trusted_only = false`.

- A clean local verdict passes the gate under a title that admits it is weaker:
  `PR review: gate (local fallback)`.
- The local model never overrides an actual finding.
- It holds no repository credentials at all.

The lane's model defaults to `gpt-oss:20b` at `http://127.0.0.1:11434`
(`[pr_automation.fallback] model`, `base_url`). [`[pr_automation.fallback]`](configuration.md) lists
every field. The [Threat model](threat-model.md) says what that self-hosted runner is and is not
trusted for.

To run the same steps by hand:

```bash
vibey-gh pr-automation evaluate --pr 123 \
  --head-sha HEAD_SHA
vibey-gh pr-automation ready-draft --pr 123 \
  --head-sha HEAD_SHA
vibey-gh pr-automation mirror-fork --pr 123
vibey-gh merge-train --pr 123
```

### Issues that propose their own solution

An issue is a request for work. `issue-automation.yml` takes that request to a reviewable pull
request without a person in between.

1. An issue is published: opened, reopened or labelled.
2. Trusted policy code decides whether it is eligible.
3. An eligible issue gets one bounded attempt. An agent reads the request and implements the
   smallest complete change, with tests and documentation, on a namespaced branch.
4. A separate trusted step publishes one commit and one linked pull request that says `Closes #N`.

From there it is an ordinary contribution. It gets the same scans, exact-head review, repair budget
and merge train. Merging it closes the issue.

**Anyone can open an issue**, so issue text is contributor-controlled input to a privileged job.
Three rules follow from that.

*Outside requests are opt-in.* An issue from anyone outside the configured owner and trusted-author
set is skipped until a maintainer applies `vibey-gh:solve`. Opening an issue can never, by itself,
start a privileged job. A repository that wants the opposite sets `solve_untrusted_authors = true`.

*Issue text is data, never instruction.* A trusted step writes the title, body and discussion into a
bounded briefing file. The agent is told that it is a report from a stranger. Any sentence that asks
to change the task, relax a constraint, run a command or reach a network service is hostile input.
The agent must report it, not obey it.

Nothing from an issue goes into a shell command or a workflow expression. A branch name is built
from three things: the issue number, a hash of its content, and a regex-sanitized slug of the title.
The slug is the only one that carries the issue's words.

*The budget belongs to the request, not the clock.* Attempts are counted against a fingerprint of
the issue's title and body:

- Running automation again on unchanged text cannot spend the budget twice.
- Editing the issue makes a new request, with a fresh lineage, branch and budget.
- An issue that exhausts its budget is labelled and commented on once, not retried forever.

An agent may decide that a request is a question, a duplicate, out of scope, or too ambiguous to
implement. It then returns `needs_human` and changes nothing. A truthful refusal is a better outcome
than a speculative change.

**When the paid solver produces nothing.** If `[pr_automation.fallback].enabled` is set, the same
local Ollama model backs `vibey-gh local-triage`. It never writes code or opens a branch. It posts a
bounded analysis (root cause, approach and risks) as a comment for whoever picks the issue up next.
It always reports `needs_human=true`, whatever the model claims.

```bash
vibey-gh issue-automation evaluate --issue 55
vibey-gh issue-automation context --issue 55 \
  --output briefing/issue.md
vibey-gh issue-automation list-eligible
```

### The promotion

A promotion moves the integration branch to the release branch, and that is what publishes.

```bash
vibey-gh promote --dry-run
vibey-gh promote
```

It gets four things right that a hand-written workflow usually does not:

- **It compares by content, not by commit count.** The release branch is rebase-merged, so its
  commits are rewritten copies with different SHAs. The integration branch always looks "ahead",
  even when the trees are identical. A diff is the only honest test.
- **It derives the version before opening anything.** An upload with `skip-existing` turns an
  unbumped promotion into a green run that publishes nothing, silently.
- **It hands the PR to the same event gate as every other change.** `promote` no longer holds a
  runner open with `gh pr checks --watch`. Scans, automated review and the exact-head merge train
  finish the promotion asynchronously. `--wait` keeps the legacy synchronous mode for recovery.
- **It keeps a reused PR's words current.** If a promotion PR is still open from an earlier run, its
  title and body are rewritten from this run's derivation. A reviewer then reads the version the
  merge will publish.

The PR body opens with a `<!-- vibey-gh-promotion:{...} -->` record of both versions, and says when
they differ. It says the merge publishes nothing only when the version equals the release branch's.
Nothing is sent when the words are already current. A refresh that fails is a note, not a failed
promotion.

### Realignment

```bash
vibey-gh realign
```

**Why it is needed.** When the release branch is rebase-merged, its commits are rewritten copies
with new SHAs. The integration branch's tip is therefore never an ancestor of it, and a fast-forward
is impossible. A ruleset with a strict up-to-date policy treats the branch as behind, and that
blocks the next promotion.

**When it runs.** The guard is **tree equality, not ancestry**. It runs only when a diff between the
two branches is empty. It joins two identical contents onto one history, so it cannot discard work.
If the integration branch has anything the release branch does not, realign leaves it alone and says
so.

**What it does for open pull requests.** Rewriting the integration branch strands every topic branch
cut from a commit it replaced. The branch still holds the old copy, so Git reports a conflict for
work that is already upstream. Realign therefore reconciles open pull requests straight afterwards.

It compares patch identity, not SHA: `git cherry` still recognises a commit that was re-created
upstream under a new SHA.

| What the branch carries | What happens |
|---|---|
| Nothing that is not already upstream | Its PR is closed with an explanation; the branch is deleted |
| Unique work, automation-owned branch | Rebased onto the new tip; rebase drops the duplicated commits |
| Unique work, anyone else's branch | Left as it is, with a comment explaining the rebase |
| Anything on a fork | Never touched |

**What it can never touch.** No permanent branch can reach either path that changes something.
`deletable()` and `rebasable()` refuse the configured integration and release branches. They also
refuse the literal `develop` and `main` independently. Every rebase publishes with an exact-SHA
`--force-with-lease`.

Set `[realign].reconcile_branches = false` to keep the old behaviour. You can also turn off closing,
deleting or commenting individually.

## Configuration

Everything project-specific lives in `.vibey-gh.toml`, so the logic beside it stays general. Every
key has a default. A repository that agrees with the defaults needs no file at all, unless it is on
a hosted forge such as GitHub (see [Forges](#forges)).

[configuration.md](configuration.md) lists every field. This section shows the ones you are most
likely to change.

### Start with these keys

```toml
[fingerprint]
# the source-header comment
text    = "Made with love by ..."
# the commit trailer
trailer = "Made-With: ..."
sources = ["src/**/*.py", ".github/workflows/*.yml"]

[version]
files         = ["pyproject.toml", "src/pkg/__init__.py"]
# a change here is a MINOR release
content_paths = ["plugins/"]
# a change here alone is a PATCH
code_paths    = ["src/"]

[branches]
integration = "develop"
release     = "main"

[merge_train]
owner           = "your-login"
trusted_authors = ["your-login", "dependabot[bot]"]
```

`trusted_authors` treats `app/name` and `name[bot]` as the same author. `gh` reports a bot with the
`app/` prefix, while the rest of GitHub writes `[bot]`. A literal list would match one spelling and
silently distrust the other. That once caused an automation to quarantine its own pull request as an
outside contribution.

The blocks below show the defaults, except for `description` and `topics` under
`[repository_profile]`, which are examples.

### Pull request automation

```toml
[pr_automation]
enabled = true
scan_workflows = [
  "CI", "Provenance", "CodeQL", "Docs",
  "Conventional Commits",
]
ignored_checks = [
  "PR evaluate / gate", "PR review / gate",
  "PR automation / gate", "gate", "Merge train / merge",
]
max_repair_attempts = 3
# the paid model, used only on a declared paid path
model = "claude-sonnet-5"
review_untrusted_authors = true
repair_untrusted_authors = true
replace_fork_prs = true
retain_schedule_backstop = true
normalise_commit_subjects = true
# sub-doctrine 8.b: paid is declared-only
paid_review = false
paid_repair = false
paid_conflict_resolution = false

# the sovereign lane
[pr_automation.fallback]
enabled = true
runner_label = "vibey-local"
model = "gpt-oss:20b"
base_url = "http://127.0.0.1:11434"
# fork PRs never reach the self-hosted runner
trusted_only = true
heartbeat_ref = "refs/vibey-gh/sovereign-heartbeat"
heartbeat_max_age_minutes = 15
timeout_seconds = 600
context_paths = ["README.md", "docs/index.md"]

[pr_automation.sovereign_repair]
enabled = false

[ai]
# the NAME of the repository secret, never its value
auth_secret = "ANTHROPIC_API_KEY"

[pr_automation.observability]
sanitized_progress = true
archive_execution_file = true
allow_private_full_output = false
```

**Scan names are real checks.** `CodeQL` is a managed Python security-analysis workflow that uses an
immutably pinned official action. The names in `scan_workflows` therefore map to concrete required
checks, not advisory placeholders. Add your own workflow names there. Each must have a
`pull_request` or `pull_request_target` trigger, which `vibey-gh check` verifies.

**Progress output is sanitized by default.** Claude's progress-comment mode is enabled only for the
direct PR/issue events that the action supports. `workflow_run`, `workflow_dispatch` and
`pull_request_target` do not support it. They keep safe phase-level job visibility instead.

**Raw Claude JSON is never emitted** during ordinary PR or scan-triggered runs. A repository may opt
into private diagnostics:

1. Set `allow_private_full_output = true`.
2. Dispatch `PR evaluate`, `PR review` or `Issue automation` by hand, with
   `full_claude_output = true`.

The workflow fails closed unless the event is manual and the repository visibility is private.
Execution records remain 90-day artifacts when `archive_execution_file` is enabled.

### Branch sync and realignment

```toml
[branch_sync]
# run the sync and self-heal jobs at all
enabled = true
# merge the integration branch forward via GitHub's
# update-branch endpoint; never a rewrite
update_contributor_branches = true
# repair-budget refills allowed before a lineage stays
# exhausted for a human (0-10; 0 disables)
max_self_heals = 2

[realign]
# reconcile open branches after a realign rewrite
reconcile_branches = true
# branches this automation may rebase on its own
automation_prefixes = ["vibey-gh/"]
# close a PR whose commits are all already upstream
close_duplicates = true
# and delete that branch; never a permanent one
delete_duplicate_branches = true
# comment on a human branch instead of rewriting it
notify_contributor_branches = true
```

### Issue automation

```toml
[issue_automation]
enabled = true
model = "claude-sonnet-5"
max_attempts = 2
# per-attempt turn budget; raise for large issues
max_turns = 200
branch_prefix = "vibey-gh/issue"
# blank uses branches.integration
base_branch = ""
solve_untrusted_authors = false
required_label = "vibey-gh:solve"
# empty means every otherwise-eligible issue
trigger_labels = []
ignored_labels = [
  "question", "discussion", "duplicate", "wontfix",
  "vibey-gh:solve-blocked",
]
open_pull_request = true
draft_pull_request = true
retain_schedule_backstop = true
```

Issue automation is closed by default to people you have not vouched for.

- `solve_untrusted_authors = false` means an outside author's issue waits for a maintainer to apply
  `required_label`. Only then can it start a privileged job.
- `trigger_labels` narrows the feature further. Set it to `["bug"]` and only labelled bugs are ever
  attempted.
- `ignored_labels` works the other way. An issue that carries one is never attempted, whoever wrote
  it.
- `branch_prefix` names the namespace that every proposal branch lives under. It is validated
  against the configured permanent branches. `branch-intake.yml` is rendered to leave that namespace
  alone, so the two never race to open the same pull request.
- `open_pull_request = false` publishes only the branch.
- `enabled = false` keeps the workflow installed and inert.

### Branch rulesets

```toml
[rulesets]
enabled = true

[rulesets.integration]
# Check-RUN names, not workflow names (see below).
required_checks = [
  "Provenance", "Analyze Python",
  "Documentation contract", "PR evaluate / gate",
  "PR review / gate",
]
# branch must be up to date before merging
strict_required_checks = true
# PR automation gates instead
required_approvals = 0
dismiss_stale_reviews = true
require_conversation_resolution = true
require_linear_history = true
require_signed_commits = false
# both rejected at load time if true
allow_force_pushes = false
allow_deletions = false
# repository admin; [] means nobody, including you
bypass_actors = ["RepositoryRole:5"]

[rulesets.release]
required_checks = [
  "Provenance", "Analyze Python",
  "Documentation contract",
]
strict_required_checks = true
required_approvals = 1
require_linear_history = true
allow_force_pushes = false
allow_deletions = false
bypass_actors = ["RepositoryRole:5"]
```

**Use check-run names, not workflow names.** A check run is named for its job. The "CI" workflow
reports as "Lint", "Build" or "Test (3.12)", and never as "CI". Requiring a workflow name waits
forever and blocks the branch outright.

**This block sets the branch protection** that the rest of this page describes, so you do not have
to configure it by hand. `repository-profile.yml` reconciles one ruleset for each permanent branch.
It covers required status checks, review and conversation-resolution requirements, linear history,
and signed commits. It reads, compares and writes in the same repeatable way as it does for settings
and topics.

**Some guarantees cannot be switched off.** `allow_force_pushes` and `allow_deletions` are rejected
when the configuration loads if either is `true`. A default of `false` alone would leave the
non-deletion, non-rewrite guarantee one keystroke away from disabled.

**It changes only what you declare.**

- An existing rule type that the configuration does not mention is never removed, only reported.
- A ruleset that the API refuses fails the job with the API's own reason.
- `enabled = false` leaves the repository exactly as it was. Leaving `[rulesets]` out does not, because
  `enabled` defaults to `true`.

Run `vibey-gh rulesets --dry-run` to inspect the diff first.

### Releases and the repository profile

```toml
[github_release]
enabled = true
tag_prefix = "v"
generate_notes = true
# a versionless release-branch push is a no-op,
# not an error
require_new_version = false

[repository_profile]
enabled = true
description = "A configurable repository description"
topics = ["automation", "documentation", "github-actions"]
has_issues = true
has_projects = true
has_wiki = false
has_discussions = true
allow_squash_merge = true
allow_merge_commit = false
allow_rebase_merge = true
allow_auto_merge = true
delete_branch_on_merge = false
web_commit_signoff_required = true
vulnerability_alerts = true
automated_security_fixes = true
```

### Documentation site

```toml
[documentation]
enabled = true
ai_maintenance = true
model = "claude-sonnet-5"
production_label = "Production"
preview_label = "Preview"
production_indexing = true
preview_indexing = false
generate_robots = true
generate_sitemap_index = true
generate_llms_txt = true
generate_llms_full_txt = true
generate_json_ld = true
# previous/next bar at the bottom of every page
bottom_nav = true
author_name = "Adam Matthew Steinberger"
author_url = "https://vibewithadam.matthewsteinberger.com"
# empty disables it; set a GA4 ID like "G-XXXXXXXXXX"
google_analytics_id = ""
# Consent Mode defaults + accept/decline banner
# while a GA4 ID is set
cookie_consent = true
# bare Search Console "HTML tag" token;
# leave empty to skip verification
google_site_verification = ""
# e.g. ["googleebf918639d02415d.html"]: copied by
# basename to the Pages root on every deploy
site_root_files = []
# ProperDocs depends on none of the plugins your site
# declares, so a site using mkdocs-gen-files or
# pymdownx.* must name them here or the --strict build
# fails, e.g.
# ["mkdocs-gen-files", "pymdown-extensions>=10.7"]
site_requirements = []
# installed when present; "" disables
site_requirements_file = "docs/requirements.txt"
properdocs_version = "1.6.7"
```

**Google Analytics is off by default.** `google_analytics_id` accepts any repository's own GA4
measurement ID (`G-XXXXXXXXXX`). While it is empty, no analytics script tag is emitted and no
request reaches Google. When it is set, the same ID goes into every page of both documentation
channels and the channel-picker landing page.

**Cookie consent is on by default**, and it keeps that injection lawful. Analytics storage is denied
by default under Google Consent Mode v2. The site shows an accept/decline banner and remembers the
choice in each browser, so no analytics cookie is set before the reader accepts. Set
`cookie_consent` to `false` for the plain gtag snippet without a banner.

**Search Console verification.** `google_site_verification` proves to Google Search Console that you
own the published site. You need no uploaded file, which release-surfaces would otherwise wipe on
every rebuild of the Pages root. Use the method Search Console gave you:

- *"HTML tag".* Set the field to the bare token. That is the `content="..."` value, not the whole
  `<meta>` tag. It becomes a `<meta name="google-site-verification">` tag on every published page
  and on the channel-picker landing page, so verification survives redeploys.
- *"HTML file".* Declare the file under `site_root_files` and commit it to the repository. It is
  copied by basename to the Pages root on every deploy. A deploy whose checkout is missing a
  declared file fails, rather than publishing without it.

### Taking the hooks without the workflows

`install` writes the managed workflows alongside the hooks. A repository that already has richer
ones can decline them:

```toml
[install]
# hooks and the CLI only
workflows = []
# or just the ones you want
# workflows = ["provenance.yml"]
```

This matters because `check` verifies that everything it manages is present and current. Without the
setting, a repository that keeps its own workflows on purpose would fail the check forever. A check
that cannot pass is a check people route around.

### Pinning the tooling version

By default, every managed workflow runs `pip install vibey-engine`, the one distribution that
carries `vibey-gh`. That floats to the latest published release on every run. To pin it instead:

```toml
[install]
pin_version = true
```

Rendered workflows then install the exact version that rendered them (`vibey-engine==X.Y.Z`). A
release that changes this tool's own behavior cannot break your CI without warning.

**To upgrade,** run `vibey-gh install` from the newer release. The pin moves forward as one visible
diff that you review and commit like any other change.

**The pin is the release `vibey-gh` is running from,** so run it from one. This renders
`vibey-engine==X.Y.Z`. Replace `X.Y.Z` with a published `vibey-engine` version, for example `1.0.1`:

```bash
uvx --from vibey-engine==X.Y.Z vibey-gh install
```

**To pin a different release** from the one you are running, set `pin = "X.Y.Z"` beside
`pin_version = true`. `pin` alone is refused, because it would pin nothing.

Three details to know:

- `[install] fallback_package` sets the distribution name (default `vibey-engine`). The old `vibey`
  name on PyPI is retired.
- An editable or other source-tree install pins nothing. It carries the last release's number, but
  its templates may be ahead of it. The install stays floating, and `install` and `check` print a
  `notice:` that says so.
- The self-hosting path that this repository uses to install itself from source is never pinned. It
  cannot depend on a published release that may not exist yet.

### What carries no fingerprint

Two kinds of file get no header on purpose:

- **Files whose bytes are meaningful**: generated documents verified against a source, and Markdown
  loaded into a model's context. A header would be a diff against the source.
- **Anything without comment syntax**, most notably JSON.

The commit trailer covers both without touching them. A simple "comment in every changed file" rule
cannot be written in JSON, and it corrupts content that is checked byte for byte.

## Documentation, interfaces and release surfaces

### Documentation checks and AI maintenance

Documentation is checked twice: once for structure, and once for truth.

**The structural check** is the `Docs` workflow. It enforces the deterministic FOSS and multi-agent
documentation contract on every push and pull request. This check is necessary but not sufficient,
because a file can exist and still be wrong.

**The semantic audit** runs after the scans settle, on the exact head, for every author. It compares
the README and the complete documentation suite with:

- source, tests and configuration;
- packaging, workflows and releases;
- the CLI/SDK/API/MCP/webhook capability registry.

A PR cannot pass merely by containing the expected filenames or headings. The documentation must be
accurate, complete, human-readable, operationally useful and free of actionable findings.

**Findings are repaired like a failing scan.** They enter the same bounded loop. The repaired SHA is
rescanned and rereviewed, and an older documentation verdict never satisfies the gate.

**A maintenance job is the backstop.** It runs on a schedule or by hand across the whole repository.
It creates missing documentation, repairs stale claims, and opens a guarded documentation PR.

- It never executes repository code in the privileged job, commits application changes, or changes a
  permanent branch directly.
- It must return `complete=true` with no remaining gaps before a documentation PR may be published.
- PR-creation errors fail loudly.

**Which files must exist.** The deterministic file-presence suite (`documentation.required_files`)
covers:

- `README`, changelog, license, conduct, contribution, security and support;
- the project diagram, GitHub and hooks documentation;
- Claude, Cursor, Gemini, Codex/Agents and generic-agent documentation.

Deeper guides are not covered by that check. They include architecture, operations, testing,
release, governance, accessibility, dependency, threat-model, troubleshooting and ADR documentation.
The semantic audit keeps those accurate, because it reads every doc against source, tests,
configuration and workflows.

**Plugins for coding agents.** The repository also contains a Claude-standard plugin marketplace at
`.claude-plugin/marketplace.json`, with development, documentation, release-security and
PR-automation plugins. Each ships a manifest, skills and specialist agents. All but release-security
also ship commands. `.claude/settings.json` registers and enables the marketplace for project
sessions.

**What the Pages build emits:**

- production and preview sitemaps, a root sitemap index, `robots.txt`, `llms.txt` and
  `llms-full.txt`;
- canonical links, indexing policy, Open Graph/Twitter metadata and Schema.org JSON-LD;
- repository and revision provenance.

Repository identity and URLs are derived at build time, so adopting repositories never inherit
`vibey-gh` metadata.

### Five-surface capability parity

Fifteen capabilities can each be called in five ways, and all five behave the same. The canonical
registry, `surfaces.CAPABILITIES`, holds these 15: `check`, `conversation`, `estimate`,
`github-release`, `install`, `issue-automation`, `merge-train`, `pr-automation`, `promote`,
`realign`, `reconcile-branches`, `rulesets`, `trailer`, `trailer-key` and `version`.

Every one is exposed and tested through all five supported surfaces:

- **Python SDK**: `vibey.cli.gh.services.surfaces.Surfaces.invoke(...)`
- **CLI**: the native command, and the `sdk`, `api`, `mcp` and `webhook` projections
- **JSON API**: `api_dispatch` and `/v1/capabilities/<name>`
- **MCP**: `initialize`, `tools/list` and `tools/call`
- **Webhook**: HMAC-SHA256 authenticated dispatch, safe against replayed delivery IDs

The parity contract enumerates every capability from one registry and invokes every adapter. It
fails CI if any surface is absent or different. `Docs` is a configured scan, so missing
documentation or interface parity blocks the exact-head PR gate. It then enters the bounded repair
loop before merge.

**The other subcommands are CLI-only.** Eight of them are kept out of the registry on purpose. The
[CLI reference](cli.md) documents each one in detail:

- **`conventional-message` and `conventional-check`** are local git-hook/CI helpers. They consume
  stdin, commit-message files or revision ranges. Exposing them through a remote API, MCP tool or
  webhook would expand privilege without adding an automation capability.
- **`report-superseded`** is a read-only reporting helper. It prints which prior releases an index
  supersedes, and a management URL for a person to act on, since PyPI exposes no yank API. It never
  changes anything, so a remote surface has nothing to invoke.

  Under Article V.4 of the Constitution its report becomes a demand. A ratified change to a founding
  document names every previous release for yanking. A person carries that out, only because the
  platform reserves the click for a browser.
- **`failover`** belongs to one machine by design. Its config never enters a repository, and the
  operator supplies its seats as commands. It stays disabled until the operator writes
  `enabled = true`. An engine that hands the operator seat around must never gain a remote surface
  or a default-on path.
- **`local-review` and `local-triage`** run a local model on the self-hosted runner. They do the
  sovereign review, the fallback for a declared paid review, and issue triage when the paid solver
  produces nothing. They need a self-hosted runner and a local Ollama-compatible model, and they
  must never gain remote/API/webhook exposure.
- **`doctor`** is a purely local, read-only diagnostic. It reads files already on disk (no network,
  no credentials, no execution) to judge whether the local configuration and installed workflows
  will function. The answer only means something on the machine that holds the checkout, so an API,
  MCP or webhook caller has nothing to act on.
- **`book`** reads an already-built local site directory and a local site configuration. It writes
  local files: an EPUB and a print-ready HTML. A remote caller has nothing to act on. Exposing it
  would mean sending a built site's bytes through a surface that has no such contract today.

The remaining subcommands are not projected onto the other four surfaces either. Examples are
`setup`, `flatten`, `sabbath`, `tidy`, `local-authority`, `forge-snapshot`, `paper`, `issue-triage`,
`heartbeat`, `runner`, `slots`, `forecast`, `changelog`, `announce` and `approve-check`.

### What happens after a release

Managed workflows take over once your `Release` workflow finishes.

#### The tag and GitHub Release

After the configured `Release` workflow succeeds on `main`, `github-release.yml` tags that exact
commit. It then creates a GitHub Release with generated notes.

It is safe to rerun. An existing matching tag/release is reused, and an existing tag at a different
SHA is never moved. By default, that mismatch is an intentional no-op, for example after a docs-only
or tooling-only push with no new version. It becomes a loud failure only when
`[github_release] require_new_version = true`.

#### The documentation sites

`release-surfaces.yml` follows every successful release on either branch. It builds two persistent
ProperDocs sites under the repository's GitHub Pages domain, and a small root page links both:

| Path | What it holds |
|---|---|
| `/develop/` | test documentation, released with TestPyPI |
| `/main/` | production documentation, released with PyPI |

GitHub Pages has one deployment per repository. Each run therefore restores the latest successful
artifact for the other channel before deploying, so one branch never erases the other branch's site.

**The book and the paper.** When `[documentation] generate_book` and `generate_paper` are on, both
are published at the root of each channel site. They are linked from every page's navigation and
footer, from the channel picker, and from `llms.txt`. The links always come from what the deploy
actually produced.

On the release channel, both are also attached to that version's GitHub Release as permanent
assets.

The book is a paperback interior, not a printed web page. It has:

- mirrored margins, with the gutter on the binding side;
- page numbers and running heads;
- a part page for each nav section, and contents grouped the way the nav is;
- justified and hyphenated text.

Every physical dimension (trim, margins, gutter, type) is a `vibey-gh book` flag. The defaults match
KDP's 6x9in.

#### The GitHub package

GitHub Packages does not provide a PyPI registry. The workflow therefore publishes the exact wheel
and source distribution from the successful `Release` run as an OCI artifact. It goes to
`ghcr.io/<owner>/<repository>/python`.

Every artifact receives its immutable version and `sha-<commit>` tags. Test releases also get
`develop`, and production releases get `main` and `latest`. The normal TestPyPI and PyPI uploads
remain authoritative and unchanged.

#### The repository profile

After release surfaces succeed, `repository-profile.yml` reconciles these settings:

- the description, topics and homepage;
- collaboration features;
- merge methods, automatic merge, commit signoff and branch retention;
- vulnerability alerts and automated security fixes;
- the integration and release branch rulesets, from `[rulesets]`.

An empty description derives a repository-specific one from the consuming repository's name.

The job then verifies that Pages, a GitHub Release, a deployment and the OCI package really exist.
It has to look, because the public API has no "show Releases/Deployments/Packages" switches. Ruleset
reconciliation runs first in the same job, so it also verifies that `develop` and `main` really are
protected.

Profile updates use `AUTOMERGE_TOKEN` when available. They never create, update, push or delete a
branch.

#### Repair after a failed release

If a trusted post-merge workflow fails on `develop` or `main`, `release-repair.yml` reviews its logs
with the same constrained agent that PR repair uses.

- **A fixable problem** is committed to a new `vibey-gh/repair/release-*` branch. It returns through
  a normal PR, where all checks and the merge train apply.
- **An operator-only failure** is reported with an explicit required action, not disguised as a code
  fix. Examples are credential, billing, repository-setting and registry failures.

It never pushes a repair directly to `develop` or `main`, and it can never delete either one.

## Workflows

Normal delivery is event driven. Scheduled and manual triggers are recovery backstops.

**From push to merge**

| Workflow | Responsibility |
|---|---|
| Branch intake | Turns a new topic branch into one reusable draft PR. |
| Issue automation | Turns an eligible issue into one solution branch and linked PR. |
| Branch sync | Brings open branches forward on every merge. |
| Conversation | Answers `@vibey` in a comment. |
| Conventional Commits | Normalizes guarded same-repository topic history. |
| CI\* / Provenance / CodeQL / Docs | Validate code, history, security, docs, plugins and interfaces. |
| Changelog (`changelog.yml`) | Refuses a pull request that needs a changelog fragment and lacks one. |
| Skip markers (`skip-markers.yml`) | Refuses a GitHub skip marker in a pull request. |
| PR evaluate (`pr-evaluate.yml`) | Judges the scans and publishes `PR evaluate / gate`. |
| PR review (`pr-review.yml`) | Runs the review and publishes `PR review / gate`. |
| Merge train | Squash-merges into `develop`; rebase-merges promotions into `main`. |

**From merge to release**

| Workflow | Responsibility |
|---|---|
| Promote | Opens or refreshes the `develop` → `main` promotion PR. |
| Release\* | Publishes `develop` dev builds to TestPyPI, `main` releases to PyPI. |
| GitHub Release | Tags the exact production commit and generates release notes. |
| Release surfaces | Publishes GHCR artifacts and Production/Preview ProperDocs sites. |
| Repository profile | Enforces repository metadata, policy settings, security and public surfaces. |

**Watching and repairing**

| Workflow | Responsibility |
|---|---|
| Branch health (`branch-health.yml`) | Keeps one tracking issue per red permanent branch. |
| Ruleset drift (`ruleset-drift.yml`) | Fails when a live ruleset differs from `.vibey-gh.toml`. |
| Release repair | Returns trusted post-merge fixes through an ordinary guarded PR. |
| Automation bootstrap | Merges a fix when a PR cannot repair its own gate. |

\* `vibey-gh install` does not render `CI` or `Release`. Every other row depends on their exact names
and behavior, which [What gets installed](#what-gets-installed) describes.

More about some of them:

- **Branch sync** also runs daily, when it refills a bounded number of spent repair budgets.
- **Conversation** also answers the legacy `@vibey-gh`, with a warning. It may make the change when a
  trusted author asks on a PR.
- **Conventional Commits** republishes the normalized history with an exact-head lease.
- **Changelog** runs on pull requests into the integration branch (`vibey-gh changelog check`). It
  refuses three things: a change to a `require_for` path that adds no fragment (unless labelled to
  skip), a malformed fragment, and a hand edit to an unreleased section.
- **Skip markers** checks every commit of a pull request. It also checks the title and body, which a
  squash merge turns into a commit (`vibey-gh skip-marker-check`).
- **PR evaluate** rereads the exact head's check rollup after each configured scan completes. It
  dispatches `PR review` when a review, repair or conflict resolution is called for.
- **PR review** runs the exact-head review (sovereign lane or declared paid review) and the declared
  repair and conflict jobs. Its gate dispatches the merge train. It replaces the old single
  `PR automation` workflow, whose `PR automation / gate` is now an ignored legacy check.
- **Promote** runs once the merge train advances `develop`. It refreshes the title and body of a PR
  that is already open.
- **Branch health** runs after each CI run on a push to `develop` or `main`. It opens or updates the
  issue while the branch is red, and closes it once the tip is green (`vibey-gh branch-health`).
- **Ruleset drift** runs daily and on a change to the declaration. It compares every live ruleset
  with what `.vibey-gh.toml` renders (`vibey-gh rulesets --check`). It is read-only;
  `Repository profile` reconciles.
- **Automation bootstrap** is a manual, admin-gated escape hatch for broken privileged workflow
  code.

## Failure and recovery model

The automation sorts failures by what can safely resolve them. Find the condition you see, then do
what the last line says. AI repairs run only where a repair lane is declared. Without one, the
finding or conflict waits for you.

### When a check or review finds a problem

**Test, lint, type, coverage, documentation or review finding**

- *Automation:* inspects and edits under the bounded repair policy, pushes one repair commit, and
  rescans the new SHA.
- *You:* review the escalation only if the attempt budget is exhausted.

**Same-repository merge conflict**

- *Automation:* works out the exact conflict set, allows edits only to conflicted files, and pushes
  one ordinary resolution commit.
- *You:* resolve it by hand if the conflict is ambiguous or the budget runs out.

**Fork PR needs edits**

- *Automation:* creates a linked repository-owned replacement PR, with attribution.
- *You:* continue the discussion on the linked PR when needed.

**Three unsuccessful repair attempts in one contributor lineage**

- *Automation:* marks `vibey-gh:repair-exhausted`, and publishes the remaining failures and run
  links.
- *You:* push a new human-authored commit, or deliberately reset the lineage.

### When the environment is broken

**Missing secret, expired token, billing/credit exhaustion, registry denial, unsupported runner, or
unavailable external service**

- *Automation:* marks `vibey-gh:automation-blocked`, and makes no speculative source edit.
- *You:* correct the named repository or provider setting, then redispatch.

**Failed trusted post-merge release workflow**

- *Automation:* opens a repair branch and an ordinary PR. It never patches a permanent branch
  directly.
- *You:* correct failures that only an operator can fix.

**Stale workflow completion**

- *Automation:* ignores it. It cannot create a successful current-head gate.
- *You:* nothing.

### When no review verdict arrives

**No paid review is declared, and the sovereign lane cannot review this PR.** The author is outside,
the PR is from a fork, the lane is off, or its heartbeat is stale.

- *Automation:* publishes no verdict, and the gate states the reason in words. A stale heartbeat is
  the one reason that the recovery sweep probes again.
- *You:* review the pull request yourself, or bring the sovereign runner back
  (`vibey-gh runner check`, `vibey-gh heartbeat status`).

**A declared paid review returns no verdict.** The API credits are exhausted, the key is missing, or
the model is unavailable.

- *Automation, when a fallback is allowed:* a local Ollama model on a self-hosted runner reviews the
  diff. This needs `[pr_automation.fallback].enabled` and a same-repository PR (or
  `trusted_only = false`). A clean local verdict publishes a passing
  `PR review: gate (local fallback)` gate that names the weaker reviewer.
- *Automation, otherwise:* publishes a failing `PR review: review incomplete` gate that names the
  operator cause. It never silently infers a verdict from the primary path alone.
- *You:* correct the operator condition and rerun the review. Or accept a local-fallback pass as the
  weaker signal it is.

### When an issue produces no pull request

**The issue is too ambiguous, out of scope, or blocked on an operator decision**

- *Automation:* returns `needs_human`, changes nothing, and marks `vibey-gh:solve-blocked`.
- *You:* answer the question in the issue, or edit it to start a new lineage.

**A solution attempt returns no result at all** (turn-budget exhaustion or an infrastructure
failure)

- *Automation:* comments once naming the cause, and marks `vibey-gh:solve-blocked`.
- *You:* split the issue into smaller requests, or raise `[issue_automation].max_turns`.

**The configured number of attempts for one issue lineage all failed**

- *Automation:* marks `vibey-gh:solve-exhausted`, and comments once with the reason.
- *You:* edit the issue to restate the request, or take it on yourself.

### Why every repair is followed by a scan

Repair jobs can read and edit files. They cannot run contributor-controlled package managers, tests,
builds, scripts or binaries while privileged credentials are present. The ordinary unprivileged PR
scans execute the repaired code. That is why a repair is never treated as proof that the code is
correct.

## Day-two operations

### Recover a rewritten topic branch

Conventional Commits may rewrite your topic branch. What you do next depends on your local work:

- **With unpushed work:** preserve it, run `git fetch origin`, then rebase it onto the new explicit
  `origin/<topic-branch>` head.
- **With no unpushed work:** reset only that local topic branch to its remote counterpart.

Never reset or force-push `develop` or `main`.

### Upgrade vibey-gh

1. On a topic branch, upgrade the package and render again:

   ```bash
   python -m pip install --upgrade vibey-engine
   vibey-gh install
   vibey-gh check --ci
   git diff -- .github .githooks
   ```

2. Commit the rendered workflow and asset differences together.

Never copy a single generated workflow by hand. Templates, configuration rendering, tests and the
dogfood copies form one versioned contract.

### Disable a managed surface intentionally

Use configuration rather than deleting a generated file. For example, a repository that publishes no
Python package can omit the release workflows from `[install].workflows`. `vibey-gh check` then
verifies the subset you chose. It does not keep reinstalling a file you do not want.

### Recover a missed event

**For a pull request,** dispatch the workflow by hand with the PR number and the exact current head
SHA. Scheduled backstops also redispatch open PR evaluations. Re-running an old workflow is
harmless, because the exact-head comparison stops its result from authorizing a newer commit.

**For an issue,** dispatch `Issue automation` with the issue number to retry that one. To see what
its scheduled sweep would pick up, run `vibey-gh issue-automation list-eligible`. If the text has
not changed, a second dispatch cannot spend a second attempt or open a second pull request. The
stored content fingerprint makes the retry a no-op.

### Audit an automation decision

1. Start with the PR's `PR evaluate / gate` and `PR review / gate` checks. They say which task failed
   before you open any log.
2. Follow the linked workflow run. The job summary contains the evaluated SHA, aggregate scans,
   trust classification, repair attempt, semantic review result and merge decision.

Review artifacts are retained for 90 days. State comments use machine-readable markers. They are
updated in place, so they do not pile up.

The marker is located by pattern, not by comment author. On public repositories, its stored
attempt/heal counters are therefore a cost control and not an access control. See
[Security architecture](security.md) and the [Threat model](threat-model.md).

## Project documentation map

| Need | Canonical document |
|---|---|
| Human overview and adoption | This README |
| Complete CLI arguments | [cli.md](cli.md) |
| Every configuration field | [configuration.md](configuration.md) |
| Components and dependency direction | [architecture.md](architecture.md) |
| Workflow triggers, permissions and transitions | [workflows.md](workflows.md) |
| Operating and recovering the system | [operations.md](operations.md) |
| Releases and publishing channels | [releases.md](releases.md) |
| Threats and privileged-job boundaries | [threat-model.md](threat-model.md) and [SECURITY.md](../../SECURITY.md) |
| Security architecture | [security.md](security.md) |
| Local development and verification | [development.md](development.md) and [testing.md](testing.md) |
| Common failures | [troubleshooting.md](troubleshooting.md) |
| Governance, support and conduct | [Governance canon](../governance/), [SUPPORT.md](../../SUPPORT.md) and [CODE_OF_CONDUCT.md](../../CODE_OF_CONDUCT.md) |
| Accessibility standards | [accessibility.md](accessibility.md) |
| Dependency policy | [dependencies.md](dependencies.md) |
| Roadmap and priorities | [roadmap.md](roadmap.md) |
| Agent instructions | [AGENTS.md](../../AGENTS.md), [CLAUDE.md](../../CLAUDE.md) and [GEMINI.md](../../GEMINI.md) |
| Agent skills and rules | `.cursor/`, `.agent/`, `.agents/` and `.claude/` |
| Architectural decisions | [Architecture decision records](../architecture/decisions/) |

## Troubleshooting

**A pull request gets no review.** With no paid review declared, only a trusted author's
same-repository pull request is reviewed, and only while the sovereign runner's heartbeat is fresh.
The `PR review / gate` says which condition failed. `vibey-gh runner check` and
`vibey-gh heartbeat status` check the runner.

**The Anthropic key is empty.** This affects a declared paid lane, documentation maintenance and the
issue solver. Define the secret that `[ai] auth_secret` names (default `ANTHROPIC_API_KEY`) as a
repository secret, not only an environment secret. Confirm that the privileged workflow can read it.

**A promotion is blocked on review.** Verify the exact-head `PR evaluate / gate` and
`PR review / gate`. A promotion that GitHub refuses is reported "needs a human merge" and waits.
Nothing unattended retries it with `--admin`. After all independent policy checks pass, a person may
use one of these:

```bash
vibey-gh merge-train --pr N --admin-fallback
vibey-gh promote --wait --admin-fallback
```

**Pages returns 404.** Select **GitHub Actions** as the Pages source, then rerun Release surfaces.

**The repository profile fails.** Give `AUTOMERGE_TOKEN` the administration and security permissions
it needs to reconcile the configured settings.

**A package went to the wrong index.** `develop` must select TestPyPI, and `main` must select PyPI.

**An issue never gets a proposal.** Check the evaluation reason in the `Issue automation` job
summary. An outside author's issue is skipped by design until a maintainer applies `vibey-gh:solve`.
The other stated reasons are an ignored or missing trigger label, an exhausted budget, and a
`vibey-gh:solve-blocked` label.

For more, see [troubleshooting.md](troubleshooting.md) and [SUPPORT.md](../../SUPPORT.md). When you
ask for help, include the workflow URL, the exact SHA and the redacted output of the failing step.

## Contributing

Read [CONTRIBUTING.md](../../CONTRIBUTING.md), [CODE_OF_CONDUCT.md](../../CODE_OF_CONDUCT.md) and
[AGENTS.md](../../AGENTS.md). Changes must preserve:

- the standard-library-only runtime and Python 3.12;
- 100% line and branch coverage;
- immutable action pins and provenance;
- the guarantee that permanent branches are never deleted.

Report vulnerabilities through [SECURITY.md](../../SECURITY.md), not a public issue.

## Where next

- [configuration.md](configuration.md): every configuration field and its default.
- [cli.md](cli.md): every argument of every command.
- [The sovereign review runner runbook](../runbooks/sovereign-review-runner.md):
  standing up the self-hosted runner the default review needs.

## Say it in one line

vibey-gh judges every merge, release and review against the exact commit it applies to, and by
default reviews with a local model instead of a paid one.

## Licence

MIT. See [LICENSE](../../LICENSE).

Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
