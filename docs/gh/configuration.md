# Configuration reference

Configuration lives in `.vibey-gh.toml`. Every key is optional; omitted values use the
defaults below. Paths are repository-relative unless stated otherwise.

## `[fingerprint]`

| Field | Type / default | Meaning |
|---|---|---|
| `text` | string / built-in provenance sentence | Required source-header text. |
| `trailer` | string / `Made-With: ...` | Required commit trailer. |
| `sources` | string list / Python and workflow globs | Files checked for headers. |

## `[version]`

| Field | Type / default | Meaning |
|---|---|---|
| `files` | string list / empty | Version-bearing files updated by `version --apply`. |
| `content_paths` | string list / empty | Paths whose changes produce a minor bump. |
| `code_paths` | string list / `["src/"]` | Paths whose changes produce a patch bump. |
| `max_major` | non-negative int / unset | The highest major version the deriver may reach. A breaking-change marker that would carry the version past it derives a minor instead (with `max_major = 1`, `1.4.0` plus a break is `1.5.0`, never `2.0.0`), and the reason says so. While it is set, nothing is derived from or raised to a version above it: a version already above the cap is refused, not bumped (renumber it, or raise the cap), and a staged version at or under the cap beside a released one above it is kept as a renumber. `promote` refuses, and the merge train holds, a promotion whose version is above the cap. Delete the key to lift the cap. Unset, a break is a major bump. |
| `regenerate` | list of argv lists / `[]` | Commands run after every release bump to re-derive files that embed the version; what they rewrite joins the release commit, and a failure stops the release. Dev builds skip them. |

## `[promotion]`

| Field | Type / default | Meaning |
|---|---|---|
| `schedules` | cron list / `["17 8 * * 1"]` | When the promotion workflow also runs on a clock, beside following every successful merge train. Each is a five-field cron (digits, `*`, `/`, `,`, `-`). Add `"17 8 1 * *"` for a release on the 1st of every month; `[]` leaves only the merge train and a manual dispatch. A run with nothing to promote is a no-op. |

## `[branches]`, `[merge_train]`, and `[install]`

| Field | Type / default | Meaning |
|---|---|---|
| `branches.integration` | string / `develop` | Integration and preview branch. |
| `branches.release` | string / `main` | Production branch; managed automation never deletes it. |
| `merge_train.owner` | string / empty | Normalized repository-owner login. |
| `merge_train.trusted_authors` | string list / empty | Authors whose green pull requests the merge train may merge unattended (the owner is always included). Every other author's pull request is held "needs a human merge" whatever its gates and reviews say (ADR-0053); a bot matches either spelling (`app/x` or `x[bot]`). Distinct from `[unattended_approval] authors`, which says whom a delegated approver may act for. |
| `merge_train.restack_conflicts` | boolean / `true` | Let the train merge the integration branch into a conflicting or behind head itself, locally, before reporting it as stuck. GitHub computes mergeability without this repository's `.gitattributes`, so a path declared `merge=union` (see `install.union_merge_paths`) is called a conflict there and resolves here. The restacked pull request merges on the NEXT train run, once its checks have re-run against the tree that now exists. Forks are never written to, whatever this is set to. `false` reports the conflict and leaves it to a person. |
| `merge_train.protected_paths` | string list / empty | Paths the train never merges unattended. A pull request that touches one — or whose changed files it cannot list completely — is reported `needs a human merge` instead of merged, because the train's fallback to `gh pr merge --admin` would bypass the code-owner review a ruleset asks for (see `require_code_owner_review`). Shell-style globs matched case-sensitively against the whole repository-root path, where `*` also crosses `/`: `tests/live/*` protects that whole tree. A rename counts as a change to its old path too. The list comes from the paginated REST files endpoint and is checked against GitHub's own `changedFiles` count, so a truncated listing refuses rather than passes. A promotion from the integration branch is exempt: everything it carries already merged there under this check. Entries must be unique and non-empty, and a leading `/` (the CODEOWNERS habit) is refused at load because no listed path starts with one. Empty protects nothing — the behaviour before this key existed. |
| `install.workflows` | string list / all managed workflows | Exact managed subset; `[]` installs hooks and CLI assets only. |
| `install.union_merge_paths` | string list / `["CHANGELOG.md"]` | Files declared `merge=union` in `.gitattributes`, so two branches appending to the same section merge instead of conflicting. Appended to an existing `.gitattributes`, never rewriting it. `[]` declares none. GitHub's mergeability never runs the driver, so a pull request still shows CONFLICTING there while a local merge is clean, and where it does run it can keep both sides of a heading and duplicate it: a changelog is better written as fragments (`[changelog]`), with this set to `[]`. |
| `install.self_source` | string / `"."` | Where a repository that **is** the tooling keeps its own copy, for the workflows that install it. Declared rather than discovered on purpose: a workflow that searched the tree for a `pyproject.toml` declaring `name = "vibey-gh"` would be reading a pull request's own files, and a branch that adds one anywhere would get it installed with that job's permissions. The rendered workflows verify the path before using it and fall back to the published release if it does not hold the tooling. The local git hooks do not read this file: `vibey-gh install` copies an **explicitly declared** value (never the `"."` default) into this clone's `git config --local vibey-gh.self-source`, where the hooks read it, and leaves a different existing value alone and reports it. An unset key means the hooks run the `vibey-gh` on `PATH`. It also anchors `automation-bootstrap.yml`'s change scope: `gh pr diff` reports repository-root paths, so a vendored copy's automation-core files are admitted under this prefix and nowhere else. |
| `install.fallback_package` | string / `"vibey"` | The distribution the managed workflows install when `self_source` does not hold the tooling — the branch every adopter takes, since their `self_source` default `"."` never matches. A key rather than a constant so a fork, or an internal index publishing under another name, can point it at their own distribution instead of one they cannot publish to. It is the package `pin_version` pins. |
| `install.pin_version` | boolean / `false` | Pin every managed workflow's `pip install vibey-engine` — the distribution that carries `vibey-gh` — to the exact version that rendered it (`vibey==X.Y.Z`), instead of the latest release on every run. `false` keeps the historical floating install. That version is knowable in two places: in the repository that IS `fallback_package`, its own `[project] version`; everywhere else, the installed `fallback_package` release the running `vibey-gh` came from, so `uvx --from vibey==X.Y.Z vibey-gh install` renders `vibey==X.Y.Z`. An editable or other source-tree install names no release — its templates may be ahead of the number it carries — so there the fallback stays floating and `install` and `check` print a `notice:` saying why. The self-hosting path (this repository, and anything else installing from its own `pyproject.toml`) is never pinned — it installs from source regardless. Running `vibey-gh install` from a newer release moves the pin forward as one visible diff. |
| `install.pin` | string / unset | An exact release (`4.6.0`: digits and dots, nothing else) that replaces the resolved version in every pin `pin_version` renders, here and in an adopter. For the window a repository's own `[project] version` names a release no index has yet — a renumbering — when the pin rendered from it would break every install and floating would hand privileged workflows whatever is newest. A version bump does not move it. Needs `pin_version = true`; set without it, the configuration is refused. Unset, the pin resolves as `pin_version` describes. |

## `[platform]`

Which forge the repository lives on, and where. `kind` chooses the forge adapter: the only
code that knows which platform it is speaking to, so everything above it asks forge-neutral
questions ([ADR 0001](../architecture/decisions/gh/0001-forge-neutral-nouns.md), #138).

| Field | Type / default | Meaning |
|---|---|---|
| `kind` | string / `"forgejo"` | The forge. The standard names `github`, `gitlab`, `forgejo` and `bitbucket`, and every named forge has an adapter today. The sovereign, self-hosted default is `forgejo` (ADR 0002); `github`, `gitlab` and `bitbucket` are declared-only — an adopter writes the kind explicitly to leave the default. The exact word `paid` declares a paid forge without naming one and resolves to `github`, sub-doctrine 8.b's default paid forge; `vibey-gh doctor` says so. Any unadapted value is refused as unknown. |
| `host` | string / `""` | The forge's host, as a bare host name with an optional port (`forgejo.local`, `ghe.example.com`, `git.internal:8443`); a scheme, path or whitespace is refused. Empty, the selected adapter's own default applies: `forgejo.local` for Forgejo, `github.com` for GitHub (which `gh` assumes on its own, so a `GH_HOST` already in the environment still applies), `gitlab.com` for GitLab, `api.bitbucket.org` for Bitbucket Cloud (which takes an access token, or `username:app-password`, from `token_env`). Any non-empty host is handed to the selected adapter's transport. |
| `hosted_origin_hosts` | string list / `["github.com", "gitlab.com", "bitbucket.org"]` | Which `origin` hosts count as a hosted forge: `vibey-gh doctor` warns when the clone's origin is on one and no `kind` is declared. Bare host names; the list replaces the default. |

A declared `kind = "forgejo"` also moves the managed workflows
([ADR 0006](../architecture/decisions/gh/0006-rendering-the-managed-workflow-set-per-forge.md)):
`install` and `check` use `.forgejo/workflows`, render only the templates ported to Forgejo
(`provenance.yml`, `skip-markers.yml` and, once `token_env` names the variable the forge token is read
from, `changelog.yml`), name every other declared one with the reason it is not installed, and report a copy left in `.github/workflows` without removing it. No Forgejo
rendering has been run on a live runner. Every other repository keeps `.github/workflows`.

Apart from that refusal, which every command makes, only the reads that have moved onto the
adapter use this table today: the open pull request heads and the releases that the
clean-repo survey (`vibey-gh tidy`, `check --ci`) reads.
With the defaults, those run exactly the `gh` command lines, in the same directory and
environment, that they ran before `[platform]` existed.

An opt-in live test (`test/test_forge_bitbucket_live.py`, marked `network`) reads a real
Bitbucket repository, read-only. It runs only with `VIBEY_GH_NETWORK_TESTS=1` and skips,
naming the variable, unless `VIBEY_GH_BITBUCKET_REPOSITORY` (`workspace/repo-slug`) and a
token are set; the token is read from `VIBEY_GH_BITBUCKET_TOKEN`, or from the variable
`VIBEY_GH_BITBUCKET_TOKEN_ENV` names. A run that skipped is not evidence.

## `[ai]`

Where every AI step sends its requests. Unset, nothing changes: requests go to Anthropic
exactly as before this existed.

| Field | Type / default | Meaning |
|---|---|---|
| `base_url` | URL / empty | Endpoint override. Empty uses the Anthropic default. Must be `http(s)` and contain no whitespace. |
| `auth_secret` | secret name / `ANTHROPIC_API_KEY` | The repository secret authorising those requests. A name only — never a token; this file is committed. |
| `auth` | `"api_key"` or `"oauth"` / `"api_key"` | Which `claude-code-action` input carries `auth_secret`: `anthropic_api_key` (billed per token) or `claude_code_oauth_token` (a subscription token from `claude setup-token`). `"oauth"` cannot be combined with `base_url`. |

### Running the automation somewhere other than Anthropic

Every AI step runs Claude Code, which honours `ANTHROPIC_BASE_URL`. Any gateway serving
the Anthropic Messages API — LiteLLM and similar translate it to Gemini, Qwen, GitHub
Models, a model on your own machine — therefore works without this project learning a
second vendor's request shape:

```toml
[ai]
base_url = "https://your-gateway.example/v1"
auth_secret = "LITELLM_KEY"
```

That secret fills both `x-api-key` and `Authorization`, because Claude Code sends the
former while some gateways read the latter. A gateway must serve `/v1/messages` **and**
`/v1/messages/count_tokens`, and forward the `anthropic-beta` and `anthropic-version`
headers.

One caveat worth testing before you rely on it: the review and repair steps depend on
structured JSON output and tool calls, and translation layers vary in how faithfully they
carry `tool_use` arguments across providers. A provider that mangles them makes the gate
report `review incomplete` rather than approving anything — it fails closed — but the
review is then no longer running. Verify against a real pull request before turning off
the endpoint you trust.

`auth_secret` is validated as a bare secret identifier. It is rendered inside a
`${{ secrets.… }}` expression in a privileged workflow, so a name that could close that
expression is refused at load time.

## `[unattended_approval]`

The operator's grant to a delegated approver (sub-doctrine 12.f, ADR-0049). This is the
**declared** half of the grant, reviewed in a pull request like any other state (12.c). The
**live** half is the repository variable `switch_variable` names (`VIBEY_UNATTENDED_APPROVAL`
by default), which must read exactly `switch_value` (`on` by default); its value is
deliberately not a config key, because withdrawal must need no merge:

```bash
gh variable set VIBEY_UNATTENDED_APPROVAL --body off   # binds from that moment
```

Absence, `off`, empty, malformed or **unreadable** are all refusal. An approver that cannot
read its own authorization has already lost it.

With `live_switch_required = false` the declared half alone turns the grant on -- reviewed in
the pull request that sets it, which is what 12.f asks of granting -- and the variable keeps
only the power to **withdraw**, which 12.f says must never need a merge. Then an unset
variable (a clean `HTTP 404`) or one reading exactly `switch_value` leaves the grant standing,
any other value withdraws it at once, and a variable that cannot be read, or reads as
malformed, still refuses: "not withdrawn" has to be seen, never assumed.

| Field | Type / default | Meaning |
|---|---|---|
| `enabled` | boolean / `false` | Whether any delegated approval may be given. Off by default: upgrading vibey-gh is not an act of granting. |
| `branches` | string list / `[]` | Branch globs an approver may act on. Empty is refused when `enabled` — a grant naming no branch says nothing, and silence is not consent (12.d). |
| `authors` | string list / `[]` | Forge logins whose pull requests an approver may act on. Empty is refused when `enabled` — a grant that names nobody authorises nobody, and the absence of a grant is refusal rather than permission (12.f). The entry `@codeowners` expands to every login `.github/CODEOWNERS` names, `@` stripped, in order and without duplicates, so the allowlist and the owners of the protected paths cannot drift apart by one of them being edited alone. |
| `forbidden_paths` | string list / the corpus, this file, `.claude/settings.json`, `.github/**`, `CODEOWNERS` | Paths no delegated approval may ever touch. A change touching one is refused **whole** — an approver does not approve the safe subset of a pull request. Must contain `.vibey-gh.toml`, enforced: an approver may never approve a change to its own grant. |
| `require_all_gates` | boolean / `true` | Every deterministic gate must already be green. A delegated approval is added to the gates and never substituted for one. |
| `switch_variable` | string / `"VIBEY_UNATTENDED_APPROVAL"` | The repository variable holding the live switch. Declared rather than compiled in (12.h); it must be a valid variable name — a switch nobody can set is a grant nobody can withdraw. |
| `switch_value` | string / `"on"` | The exact value the switch must read. Compared byte for byte, so `On`, `on ` and an empty variable all refuse; surrounding whitespace is rejected when the configuration loads. |
| `live_switch_required` | boolean / `true` | Whether the variable must also read `switch_value` for the grant to be on. `false`: `enabled` grants, and the variable only withdraws (unset or `switch_value` = in force, anything else = withdrawn, unreadable = refusal). Must be exactly `true` or `false`. |
| `lanes` | array of tables / `[]` | Automation lanes whose pull requests the approver may also approve, drafts included, inside a bound each lane declares (see below). Empty is the grant without lanes. |

`vibey-gh approve-check PR` is what reads both halves: it exits `0` only when every condition
above holds for that pull request, and prints each one that does not
([CLI reference](cli.md)). The delegated approver runs it first and refuses on a non-zero exit,
so none of these conditions rests on a model remembering to apply it.

### Lanes

A lane (`[[unattended_approval.lanes]]`) is how the operator lets the approver vouch for the
pull requests an automated run opened, drafts included, without widening the grant. It names a
`branch` glob over the head branch, `accept_draft`, and `[[...tiers]]`: a hierarchy of path
tiers. Each changed file belongs to the **first** tier whose `paths` match it, so tiers are
declared most sensitive first, and a file in no tier refuses the whole pull request. A tier's
`max_files` bounds how many files of that kind one pull request may change (`0`, the default,
is no limit), and `paired_tests` says a change there lands only with a test somewhere in the
same pull request. A lane only ever adds refusals: `forbidden_paths`, the author bound, green
gates and the approving account's independence all still apply, a head on a fork is refused,
and withdrawing the grant (the live switch) withdraws every lane with it. A lane with no tiers
is rejected when the configuration loads, because it would bound nothing.

`authors` is the bound `branches` cannot express: a branch glob says nothing about who pushed
to it. A repository with no `.github/CODEOWNERS` expands `@codeowners` to nothing rather than
failing to load — safe only because it fails closed. Both "no CODEOWNERS file" and "CODEOWNERS
names nobody" leave the allowlist empty, and an empty allowlist authorises nobody, never
everybody; an enabled grant left with no authors is refused outright.

Choosing `forbidden_paths` is the other half of the design when `branches` is wide. The test for an
entry is whether a change there could alter **what a gate measures**, **who may approve**, or
**what an agent may do**. Two that are easy to miss: `.github/workflows/**` is *generated*, so
forbidding only the rendered copy leaves every gate editable through its templates; and
`pyproject.toml` carries the coverage floors and pytest's `addopts`, so a one-line edit there is
a gate change wearing a dependency's clothes.

## `[pr_automation]`

| Field | Type / default | Meaning |
|---|---|---|
| `enabled` | boolean / `true` | Enable event-driven evaluation, review, repair, and gating. |
| `scan_workflows` | string list / CI, Provenance, CodeQL, Docs, Conventional Commits | Workflow names that trigger evaluation. Every name must be a workflow with a `pull_request` or `pull_request_target` trigger — one that only runs on `push` can never complete for a pull request, so `state` never leaves `pending`, the gate never publishes, and — made a required check — no pull request can ever merge. `vibey-gh check` fails on any named workflow that exists but cannot fire for a pull request; a name absent from `.github/workflows/` is not an error. |
| `ignored_checks` | string list / orchestration checks | Checks excluded from the ordinary rollup. Own checks are always ignored. Also subtracted from `[rulesets.integration] required_checks` to give the gates `automation-bootstrap.yml` waits on. |
| `max_repair_attempts` | integer / `3` (1–10) | Repair budget per contributor lineage. |
| `model` | string / `claude-sonnet-5` | Review and repair model. |
| `review_max_turns` | integer / `100` | The most turns the paid exact-head review may take. A review over the limit is discarded and yields no verdict. |
| `review_untrusted_authors` | boolean / `true` | Require exact-head outside-author review. |
| `repair_untrusted_authors` | boolean / `true` | Permit constrained outside-author repairs. |
| `replace_fork_prs` | boolean / `true` | Repair forks through linked repository-owned PRs. |
| `retain_schedule_backstop` | boolean / `true` | Retain scheduled recovery beside event triggers. |
| `normalise_commit_subjects` | boolean / `true` | Whether `Conventional Commits` REWRITES a nonconforming subject or only reports it. The automatic form is `chore: <the original subject>`, which conforms without choosing a type — so a fix normalised this way is filed as a chore. Set it `false` where the author should pick the type; the check still runs and still fails the pull request. |
| `plugin_marketplaces` | string list / empty | Claude Code plugin marketplaces loaded by the review, repair, and conflict-resolution jobs. Each entry is an `https://` Git URL, or a repository-relative path resolved inside the trusted checkout of the default branch (never the pull request's own tree). Empty by default: a marketplace that cannot be cloned fails the review outright. |
| `plugins` | string list / empty | Plugins those jobs install, each `<plugin>@<marketplace>`. Requires at least one `plugin_marketplaces` entry. |
| `paid_review` | boolean / `false` | The declaration [sub-doctrine 8.b](../governance/doctrines.md) asks for before the exact-head review reaches a paid model: may the `review` job call `anthropics/claude-code-action` with `[ai] auth_secret` (by default `ANTHROPIC_API_KEY`)? **False by default**, because 8.b makes a paid counterparty declared-only — undeclared means sovereign only. See [the paid-review declaration](#the-paid-review-declaration-paid_review) below. Must be a TOML boolean; a string or a number is refused when the file is loaded. |
| `paid_review_first` | boolean / `false` | With `paid_review`, ask the paid reviewer first: when the `[ai] auth_secret` secret is defined, the paid reviewer answers the whole review first, and the sovereign lane runs afterwards only if that gives no verdict. On `auth = "oauth"` this applies only to a trusted author's head in this repository. |
| `paid_repair` | boolean / `false` | The same declaration for the `repair` job, which hands failing scans (or a declared paid review's findings) to the paid model to edit the branch. Undeclared, the job — and `mirror-fork`'s repair case — is never scheduled, and the gate reports failing scans as `PR review: needs a human (failing scans)`, ending `needs a human: automated repair needs a paid model, and none is declared (8.b).` A declared paid review's findings are then reported with that sentence too, never with a promise that repair will address them. |
| `paid_conflict_resolution` | boolean / `false` | The same declaration for the `resolve-conflict` job, which hands a merge conflict to the paid model. Undeclared, the job — and `mirror-fork`'s conflict case — is never scheduled, and the evaluation's step summary says `needs a human: automated conflict resolution needs a paid model, and none is declared (8.b)` (the gate publishes nothing for a conflict). |

### The paid-review declaration (`paid_review`)

Every pull request needs one automated verdict on its exact head before the merge train
will take it: that is the `PR review / gate` check. Who gives that verdict is this key's
whole question.

**Undeclared (`false`, the default).** No paid model is asked anything. The
[sovereign lane](#pr_automationfallback) — a local model on a runner you own — answers the
**whole** review: the verdict on the diff (`pass`, `summary`, `findings`) *and* the sixteen
documentation-contract judgments. It is offered for exactly one kind of pull request: a
**trusted author** (the owner or `[merge_train] trusted_authors`) whose head is **in this
repository**, while the lane is switched on and its heartbeat is fresh. The local model is
handed the diff and the pages listed in `[pr_automation.fallback] context_paths`, fetched
read-only at the exact head, and its verdict says so: its summary begins
`[SOVEREIGN LANE — <model> — whole review]` and names the documents it judged against,
because this is a judgment of the change, not a repository-wide audit. The paid `review`
job is skipped before GitHub schedules it, so nothing on that path reads the API secret.

Every other pull request gets **no automated pass**. The gate fails and says why, in these
words:

| The pull request | What `PR review / gate` says |
|---|---|
| comes from a fork | `needs a human review: the head is in a fork (<owner/name>), which never reaches the self-hosted sovereign runner (no paid review is declared, 8.b).` |
| has an author who is not trusted | `needs a human review: the author is not a trusted author of this repository, and the sovereign lane reviews trusted authors only (no paid review is declared, 8.b).` |
| arrives while the lane is off | `needs a human review: the sovereign lane is switched off ([pr_automation.fallback] enabled = false) (no paid review is declared, 8.b).` |
| arrives while the runner is down | `needs a human review: the sovereign lane is not ready: <the heartbeat probe's own reason> (no paid review is declared, 8.b).` |
| was reviewed, but the model gave no verdict | `needs a human review: the sovereign lane produced no verdict: <its reason — an unreachable model, an unusable answer, a diff or page that could not be fetched> (no paid review is declared, 8.b).` |

The last two are titled `PR review: review incomplete (needs a human review)`, so the
scheduled recovery sweep re-probes them once the runner beats again; the others are titled
`PR review: needs a human review`. A whole review that fails reports its findings (or, with
none, that it returned `pass=false` without one) and is **never** handed to automated repair:
a local model's finding is a lead for a person to check, and repair is itself a paid agent.
The merge train already holds any pull request from an author outside `trusted_authors` for a
human merge (ADR-0053), so this is the same rule seen from the review side.

**Declared (`true`).** The two-lane review, exactly as before this key existed: the
sovereign lane carries the diff half for a trusted author and the paid reviewer answers the
documentation-contract half; for anyone else the paid reviewer answers the whole review and
the local verdict is held in reserve (see [`[pr_automation.fallback]`](#pr_automationfallback)).

**A refused paid call is named as one.** When the API refuses a paid call — an exhausted
credit balance, a revoked key — `claude-code-action` still ends with `Result subtype:
success`, which is false. The review, repair and conflict-resolution jobs read the
execution record instead: when it carries `is_error`, the step fails with `the paid
<review|repair|conflict resolution> was refused by the API: <the API's text, or "no reason
given">`, and the gate repeats that sentence rather than a bare job result.

**One key per paid use.** `paid_review`, `paid_repair` and `paid_conflict_resolution` each
declare one job, the way `review_untrusted_authors` and `repair_untrusted_authors` split the
same two jobs by author: whether a paid model may *judge* a change and whether it may *edit*
the branch are different questions, and a repository may answer them differently. With all
three false — the default — no job in `pr-review.yml` that references the paid model or its
secret can be scheduled, so the `[ai] auth_secret` repository secret can be deleted.

### `[pr_automation.observability]`

| Field | Type / default | Meaning |
|---|---|---|
| `sanitized_progress` | boolean / `true` | Request safe action progress only for Claude-supported direct PR/issue events; automated workflow events retain phase-level job visibility. |
| `archive_execution_file` | boolean / `true` | Retain each Claude execution record as a 90-day workflow artifact. |
| `allow_private_full_output` | boolean / `false` | Permit an explicit manual diagnostic run to emit raw Claude JSON, but only in a private repository. |

Raw output additionally requires a manual `workflow_dispatch` with
`full_claude_output = true`. Event-triggered runs can never enable it, and the workflow
fails closed when repository visibility is not private.

### `[pr_automation.fallback]`

The sovereign review lane: a local model on the operator's own runner. With no paid review
declared (`paid_review = false`, the default) it answers the **whole** review for a trusted
author, as [described above](#the-paid-review-declaration-paid_review). The rest of this
section describes the declared path (`paid_review = true`), where it reviews the
**diff-groundable half** of every pull request's exact-head review (`pass`, `summary`,
`findings`) FIRST, whenever its heartbeat is fresh (sub-doctrine 8.a, #133). The table keeps
its original name because it began as a fallback, and it still is one: the same verdict is
what the gate reads when the paid path returns **no verdict at all** — an exhausted API
key, expired credentials, an unavailable model. Because the gate is a required check, that
failure otherwise turns a billing problem into a hard stop on every pull request.

Whose review it carries is decided per pull request. For a **trusted** author (the owner or
`trusted_authors`) in this repository, the local verdict carries the diff half and the paid
reviewer answers only the sixteen documentation-contract judgments, reporting its own prose
and findings as `wider_summary` and `wider_findings`; the gate names the lane behind each
half. For **any other** same-repository author the local verdict is held in reserve: the
paid review still covers the whole change, including its correctness and security review,
and the local verdict is read only if that review returns no verdict. A fork never reaches
the lane while `trusted_only` is on.

| Field | Type / default | Meaning |
|---|---|---|
| `enabled` | boolean / `true` | Whether the sovereign fallback job (`review-sovereign`) can run at all. **On by default, per sub-doctrine 8.a:** the sovereign path is the preference, so it is not the one that has to be opted into. That costs an adopter nothing until they stand a runner up, because the **heartbeat** gates scheduling rather than this flag — a repository with no fresh `heartbeat_ref` never offers the lane. Once a runner does exist, keep `trusted_only` true: GitHub says self-hosted runners should "almost never be used for public repositories". |
| `runner_label` | string / `"vibey-local"` | Label the sovereign job targets, alongside `self-hosted`. |
| `runs_on` | string / `""` | Where the sovereign lane runs. Empty: a self-hosted runner carrying `runner_label`, ready only while its heartbeat is fresh. A GitHub-hosted runner label (for example `"ubuntu-24.04-arm"`): the review job runs there, starts Ollama and pulls `model` itself, and `vibey-gh sovereign` reports it ready without a heartbeat, because a hosted runner cannot be offline. A hosted CPU is far slower than a local accelerator, so set `prompt_tokens_per_second` and `output_tokens_per_second` to what that runner measures, or large requests reach their deadline with no verdict. Anything but one plain runner label is refused. |
| `model` | string / `"gpt-oss:20b"` | Model tag served by the Ollama-compatible endpoint. |
| `base_url` | string / `"http://127.0.0.1:11434"` | Where the local model listens. |
| `route` | string / `"auto"` (`auto`, `loop` or `direct`) | How a review or triage reaches the model (8.c). `auto`: through sovereignloop (`loop_command`) when `VIBEY_BUS_AMQP_URL` is set and the loop says it can answer, else directly to `base_url`. `loop`: through sovereignloop or not at all; with nothing to answer it, no request is sent and there is no verdict. `direct`: always `base_url`. The verdict's summary names the route taken and, when `auto` went direct, why. A request that fails on the loop is never re-sent directly. |
| `loop_command` | list of strings / `["vibey", "loop", "ask"]` | The program that asks the loop (`docs/reference/cli.md`). It must be on the runner's `PATH`. |
| `trusted_only` | boolean / `true` | Never run the sovereign lane for a fork pull request. |
| `heartbeat_ref` | string / `"refs/vibey-gh/sovereign-heartbeat"` | The git ref `vibey-gh sovereign --beat` publishes to and the workflow reads back, so "is the local lane alive?" is answered by something the lane itself had to write. A beat is published only while a runner carrying `runner_label` is registered and online (read with the runner's own login) and `base_url` answers with `model`; otherwise nothing is pushed and the ref goes stale. It replaces the previous heartbeat by compare-and-swap and goes through the pre-push gate, which lets it through by its own rule: every ref outside `refs/heads/` and `refs/tags/`, every commit the empty tree with no parents. |
| `heartbeat_max_age_minutes` | integer / `15` | How stale that heartbeat may be before the local lane is treated as down. A ref that stopped moving is indistinguishable from a runner that stopped, which is the point — both mean do not route work there. |
| `max_diff_chars` | integer / `60000` | For the diff half, the most characters of diff one request is shown. A longer diff is **never cut**: a verdict on part of a diff would pass the rest unread. It is reviewed whole in parts instead (`max_chunks`), each part at most this long; with `max_chunks = 1`, or a diff with no file or hunk boundary to split at, it is refused and the gate asks a human. A **whole** review (no paid review declared) is bounded by the window rather than this, and never cuts the diff either. It never bounds the documents; `max_document_chars` does. |
| `max_document_chars` | integer / `120000` (at least 1000) | The most characters of `context_paths` documents a whole review is shown, whatever the window would allow. The documents' own limit, never the diff's: when they shared `max_diff_chars`, this repository's two pages already took 59,607 of its 60,000, and a few hundred more characters of README cut a page, so every pull request's review claimed the diff half alone and its gate asked a human. The default is about twice what those pages hold today; the window is what usually binds. |
| `context_window` | integer / `65536` (4096–1048576) | The model's context window in tokens, **as your host measured it**: every local request is sized from everything it sends (system prompt, user prompt, schema) and must fit inside it beside `reasoning_reserve_tokens`. A request that does not fit is **never sent**. Left to its defaults Ollama does not refuse an oversized prompt: it cuts it to about half the window and the model answers about the rest, with no error (measured on Ollama 0.34.2 with `gpt-oss:20b` at a 32,768 window: a 36,798-token request was read as 16,386 tokens). So every request is also sent with `truncate: false` and `shift: false`, which makes Ollama 0.34 refuse it with HTTP 400 — reported as `the model server refused the request (HTTP 400): …`, never as an unreachable model — and carries two random check codes, one at each end of the prompt, that the answer must echo; a reply that does not echo both is refused. A diff that does not fit one request is reviewed in parts (`max_chunks`), each part sized the same way; a whole review chunks only when every declared document can be shown in full beside every part, and otherwise first leaves out optional documents (the last in `context_paths` first, and the verdict names them). A diff that cannot be reviewed whole either way is refused -- with `the diff (~N tokens) exceeds the sovereign model's window (M tokens) once its ~S tokens of instructions and the R-token reasoning reserve are counted` when it has nothing to split at, or naming the one hunk too large for a part -- and the gate asks for a human. The default is what this repository's host tuning chose for `gpt-oss:20b`. |
| `reasoning_reserve_tokens` | integer / `16384` | Tokens kept free for the model's reasoning **and** its answer; at least 1024 and under half of `context_window`. It is also sent as the request's `num_predict`, so the room promised is the most the model may write: before, nothing capped the answer, and PR #1312's first part reasoned ~9,950 tokens past an 8,192-token reserve until a fixed 600 s timeout cut it off, twice. A reasoning model thinks before it answers: on #1090's whole review `gpt-oss:20b` spent 3,676 tokens doing both at its default effort, but on the operator's host's Ollama log (2026-09-30/10-01) its reviews finished at up to 11,832 tokens and ones cut off by a timeout had reached 15,578, so the default covers that. A model that writes the whole reserve without finishing is refused as `the model ran out of room (done_reason=length, ...)`, naming the reserve. After each call the lane also reads Ollama's own `prompt_eval_count`, and refuses the reply if the model read more than the request was sized for — an estimate that let too much through — and reads `done_reason`, so a model that ran out of room is reported as `the model ran out of room (done_reason=length, N reasoning chars, M answer chars)`, never as a JSON error. |
| `chars_per_token` | integer / `3` (1–8) | Characters per token when estimating a prompt. Pessimistic for prose and code (#1090 measured 3.95 for `gpt-oss:20b`), but optimistic for dense text — a lockfile tokenizes at about 2.1, hex 1.9, base64 1.5, CJK 1.4, emoji 0.7 — which is why the estimate only decides what to trim, and the request itself refuses truncation. |
| `think` | string / empty | The reasoning effort sent to the model as Ollama's `think`: `low`, `medium` or `high`, or empty to send nothing and keep the model's default. Empty by default. On #1090's whole review `low` returned the same verdict in 471 tokens (default: 3,676) and 103s (243s) — one sample, not a fidelity study. |
| `timeout_seconds` | integer / `600` | The least time one request to the model is given -- one review, or one part of a chunked one. With `prompt_tokens_per_second` and `output_tokens_per_second` set, a larger request gets the deadline its size needs instead; with both `0` this is the whole bound, as it always was. |
| `job_timeout_minutes` | integer / `325` (10–350) | The wall-clock cap on the whole sovereign review job (the rendered `timeout-minutes` of `review-sovereign`). The paid review is declared `needs:` that job, so this is also the longest a slow lane can delay the paid verdict. A job that reaches it yields no verdict; the paid review still runs, and the fallback never passes on its own. 325 is what the template carried before this was a key. |
| `prompt_tokens_per_second` | integer / `200` (0–1000000) | How fast the model reads a prompt, **as your host measured it**. With `output_tokens_per_second`, each request's deadline scales with its size: `prompt tokens / prompt_tokens_per_second + reasoning_reserve_tokens / output_tokens_per_second`, never under `timeout_seconds`. Measured on 2026-10-01 on the operator's host (Apple M5, 24 GB, `gpt-oss:20b`, from the llama-server log): a 46,222-token prompt took 145 s to read (319/s) and a 57,227-token one 241 s (237/s) -- the rate falls as the prompt grows -- so the default is rounded down from the slowest. A fixed 600 s could not hold PR #1312's first part: 145 s to read, then 455 s of reasoning, cut off unfinished. Both rates set, or both `0` for the fixed `timeout_seconds`. |
| `output_tokens_per_second` | integer / `20` (0–1000000) | How fast the model writes its reasoning and answer, as your host measured it: 22.3–22.6 tokens/s on that host at a 46,000-token context, rounded down. The deadline allows the whole `reasoning_reserve_tokens` at this rate, since that is the most a request may write. `vibey-gh review-timings` reports both rates as the model sustained them on the runner that serves it, from the review job's archived outcome records, and suggests values once it has enough observations (below). |
| `slot_wait_seconds` | integer / `900` (0–3600) | How long a request may wait for the model to come free before it is sent. The model serves one request at a time (`n_slots = 1` in every load the host's Ollama logged) and other clients use it too; a request sent behind another queues inside the runner while its own timeout runs -- on 2026-09-30 a review sat ~10 minutes behind another client's request and was then cut off seconds into its own work, reported as `model_timeout`. So a one-token request for the same model at the same window goes first (through `vibey.infrastructure.gh.services.ollama_client.OllamaClient`), and the review is sent once it answers. A server that does not answer at all is `model_unreachable`; one that answers but does not come free within this wait is `model_busy`, and both are retried (`retries`). A request that started on a free model and still ran past its deadline is `model_timeout` and is **not** retried: at temperature 0 it would read and reason the same way again (PR #1312's two attempts wrote 9,943 and 10,017 tokens before the same cut-off). 900 is the longest any client of that host was seen to hold the model. `0` sends at once, as before -- and then a timeout is a transport failure, retried, since nothing says the model was free when it began. With `max_chunks` and `retries`, bounds a review's time: at most `max_chunks` requests, each waiting up to this long and then running to its deadline, each retried. |
| `max_chunks` | integer / `6` (1–64) | The most parts a diff too large for one request is reviewed in. PR #1238's diff (~57,195 tokens) did not fit a 65,536-token window beside its instructions and the reasoning reserve, and every pull request that large went to a human. The diff is split by file and then by hunk -- a hunk with context or removed lines is never cut, and only a hunk that only adds lines is split between lines (`split_added_hunks`, below) -- each file's header repeated before each run of its hunks, and each part is its own request held to every guard above: sized from everything it sends, `truncate: false` and `shift: false`, both check codes echoed, told which part it is. The parts are composed conservatively: a judgment holds only when it is exactly `true` in every part, findings are joined, and a pass needs every part to pass; the verdict records each part under `review_parts` and the head it reviewed as `reviewed_head_sha`, and the composer refuses it for any other head. A part the model cannot answer leaves no verdict at all. A diff that needs more parts than this, or holds one hunk too large for a part alone that cannot be split, is refused with the reason and the gate asks a human. `1` never splits. With `retries`, bounds a review's time: at most this many requests, each waiting up to `slot_wait_seconds` for the model and then running to its deadline (`prompt_tokens_per_second`), each retried. |
| `split_added_hunks` | boolean / `true` | Whether a hunk that **only adds lines** -- a new file's `@@ -0,0 +1,N @@`, or an insertion into an existing file -- and is too large for one part is split between lines into consecutive pieces rather than refused. The 3.1.0 promotion gave no verdict because `scripts/minimum_specs.py` was new: its 136,308 characters were one hunk, larger than the 100,852 a part could carry, so any pull request that adds a large file went to a human. Each piece is a hunk of its own, with the file's header before it and a synthesized header whose new-side range is the piece's own, so a line number the model cites is real, followed by a label -- `[piece 2 of 3 of one added hunk: new lines 1376-2750 of 1-4000. ...]` -- saying which piece of how many it is and that the file continues in other parts. Each piece is a part like any other: counted against `max_chunks`, held to every guard above, and a pass needs every part, every piece included, to pass at the one head reviewed; `review_parts` names the files each part carries a piece of under `split`. A hunk with a context or removed line is never split, a line is never cut inside (one line too long for a part alone is refused), and pieces past `max_chunks` are refused naming the split file. `false` restores the refusal of any hunk too large for one part. Rendered into `pr-review.yml` as `--split-added-hunks` or `--no-split-added-hunks`. |
| `retries` | integer / `1` (0–5) | Further attempts after the model could not be reached, or stayed busy past `slot_wait_seconds` (or, with no slot wait, did not answer in time) -- never after a refusal, a truncated prompt or an answer that could not be read, which would only say the same again, and never after a request that started on a free model and ran past its deadline. PR #1241 went to a human on one `timed out`. The failure that stands after the last attempt is coded `model_unreachable`, `model_busy` or `model_timeout` and says how many attempts it took. `0` never retries. |
| `retry_backoff_seconds` | integer / `30` (0–600) | The wait before the first retry, doubled before each one after it. |
| `context_paths` | string list / `["README.md", "docs/index.md"]` | With no paid review declared, the pages the whole review judges the documentation contract against — fetched read-only through the contents API at the exact head, never checked out, and handed to the model beside the diff. A page absent at that head is skipped and the verdict names the pages it did see; any other fetch failure stops the review. Each entry must be a plain repository-relative path: no leading `/` or `~`, no `..`, no whitespace, no glob or query characters. Their text is bounded by `max_document_chars` and by what the window leaves beside the diff, and the **last declared gives way first** (the workflow passes this order as `--context-paths`). The model is told, by name, which were cut short or left out — and because the documentation judgments were then made against less than you declared, the verdict claims the diff half alone and the gate asks a human. |
| `source_context` | boolean / `false` | Whether the review -- either scope, the diff half or the whole -- is also handed the **full text at the exact head of the files the diff changes**, as **reference only**. Measured on 2026-10-01: every one of five "blocking" findings checked was a false positive about unchanged code just outside the diff -- "ProcessReaper is not imported" (it is, at lines 51-56 of the file), "math is not imported", "the worker does not print 'draining on SIGTERM'" (it does), and two misreadings of asyncio calls whose definitions the model could not see. With this on, the review job fetches each changed, non-removed file read-only through the contents API at the exact head -- never a checkout -- into a sources directory and passes it as `--source-dir`. The model receives them in their own `<sources>` block, apart from the `<document>`s, and its instructions say what they are for: to see what the diff's lines refer to (imports, definitions, callers); never to report a finding on a line the diff did not change; never to judge the documentation contract. Sources are sized from what the diff and the documents leave -- the diff is never cut and the documents keep priority. What is left is shared, never first come first served (a long `CHANGELOG.md` listed first once took it all and left out the code the diff changed): the smallest sources are shown whole, and the rest split what remains evenly, each cut to the start of the file and the lines around each change, with the widest margin that fits and every run of lines left out marked in place as `[... lines 120-1890 not shown ...]`. A source cut short or left out is **named to the model** and in the verdict's summary, but never makes a verdict partial: sources are reference, not the documentation contract. In a review split into parts (`max_chunks`), each part is shown only the sources of the files it carries, and `review_parts` records which. A source that cannot be fetched is said in the job log and skipped, and a path holding any character but letters, digits and `. _ @ + / -`, or a `..` component, is never fetched. Rendered into `pr-review.yml` as the fetch step's `if:` and the review step's `--source-dir`. Off by default, so a review is unchanged until you declare it. |
| `max_source_chars` | integer / `60000` (at least 1000) | The most characters of sources one request is shown, whatever the window would allow (`--max-source-chars`). The window usually binds first: sources take only what is left once the instructions, the diff, the documents and the reasoning reserve are counted. |
| `max_source_files` | integer / `30` (1–300) | The most changed files fetched as sources; past it the rest are not shown and the job log says so. |
| `max_source_file_bytes` | integer / `1000000` (at least 1000) | The largest changed file, in bytes, kept as a source. A larger one -- usually generated -- is dropped after fetching, and the job log says so. A large file below it is still worth fetching: only its start and the lines around its changes are shown. This repository's `CHANGELOG.md` is already past 200,000 bytes. |
| `source_exclude` | string list / lockfiles, minified and binary formats | Changed files never fetched as sources, as shell glob patterns matched against the whole path and against its last component. The default is `*.lock`, `*-lock.json`, `*-lock.yaml`, `go.sum`, `*.min.js`, `*.min.css`, `*.map`, `*.svg`, `*.png`, `*.jpg`, `*.jpeg`, `*.gif`, `*.ico`, `*.pdf`, `*.woff`, `*.woff2`, `*.ttf`, `*.zip` and `*.gz`. Each entry may use only letters, digits and `. _ - / * ? [ ]`, and must be unique. A file holding a NUL byte is dropped as binary whatever its name. |

**Why a review has a verdict, or has none, is recorded as a code.** Every run of the review
workflow leaves a record in a small, closed vocabulary (`vibey.infrastructure.gh.services.review_outcome`): the
evaluation's (`pr-review-lane` artifact) on every run, and the gate's (`pr-review-outcome`
artifact, and the `PR review / gate` check run's `output.text`) whenever the gate runs,
superseding it. Each names the `lane` decision (`sovereign_whole`, `sovereign_carries`,
`sovereign_reserve`, `paid_only`, `none`), the `verdict` (`pass`, `fail`, `none`) and a
`code`: `reviewed`, or why not -- `scans_pending`, `scans_failing`, `blocked`,
`merge_conflict`, `paid_lane_declared_off`, `fork_head`, `untrusted_author`,
`paid_first`, `lane_disabled`, `lane_not_ready`, `gate_not_reached`, `no_pull_request`,
`tooling_unavailable`, `diff_unavailable`, `head_moved`, `documents_unavailable`,
`empty_diff`, `diff_exceeds_limit`, `diff_exceeds_window`, `chunk_budget_exceeded`,
`model_unreachable`, `model_timeout`, `model_busy`, `model_refused`, `prompt_truncated`,
`answer_incomplete`, `answer_unusable`, `record_failed`, `paid_review_refused`, `paid_review_no_answer`,
`paid_review_no_verdict`, `job_failed`, `unknown`. `vibey-gh local-review --outcome FILE`
writes the lane's own record, which the gate carries as `sovereign_code`. A code outside
the vocabulary is a malformed record, never a new category. `vibey-gh review-outcomes
[--runs N] [--repo OWNER/NAME] [--json]` reads the last runs' records -- read-only -- and
tabulates them by lane, code and verdict, stating the span of runs and when it read them,
and naming every run whose record is missing, expired or unreadable rather than counting
it.

The lane's record also says what the review asked of the model, so a deadline can be scaled
from rates measured where the model actually runs rather than carried over from another
machine. Fields are only ever added to `vibey-gh.local-review/1`, never renamed or removed:
beside the fields above it carries `model`, `runner` (the runner's own `RUNNER_ENVIRONMENT`,
`RUNNER_OS`, `RUNNER_ARCH` and `RUNNER_NAME`, those it set) and `requests`, one entry per
request attempt in order. Each entry names its `kind` (`request`, or `slot_probe` for the
one-token request that waits for the model to come free), its `part` `of` the parts and its
`attempt`, when it started (`at_seconds` into the review) and how long it ran
(`elapsed_seconds`), and how it ended: `code` from the vocabulary above (`reviewed` once a
request's answer is read as a verdict; `null` for a probe that answered) and `answered`. A
request also records the characters it sent and its estimated prompt tokens, its `num_ctx`
and `num_predict`, how long it waited for the slot, its `deadline_seconds` and the
`deadline` basis they were computed from (whether it scaled, the floor and both declared
rates). When the model answered, `ollama` holds its own counters -- `prompt_eval_count`,
`eval_count`, and `prompt_eval_seconds`, `eval_seconds`, `load_seconds`, `total_seconds`
(Ollama's nanoseconds as seconds) -- with the `prompt_tokens_per_second` and
`output_tokens_per_second` they imply, and `done_reason`. Recording changes nothing the
review decides, prints or exits with. The record is rewritten as each request starts and
ends, coded `unknown` until the review ends, so a run cancelled or killed mid-request still
names the request it was waiting on, unfinished.

`vibey-gh review-timings PATH... [--json] [--minimum N] [--by-runner-name]` reads those
records back -- a file, or a directory of downloaded `pr-review-sovereign-*` artifacts
searched recursively -- read-only. Per model and runner (environment, OS and architecture;
each runner name apart with `--by-runner-name`) it reports the requests made and how they
ended, the median, 10th and 90th percentile (nearest-rank) of the prompt and output tokens a
second Ollama counted on answered requests, never a slot probe, the requests that timed out
with their estimated prompt sizes and deadlines, and the declared rates their deadlines were
scaled at. From at least `--minimum` answered requests (default 5) it suggests
`--prompt-tokens-per-second` and `--output-tokens-per-second`: the 10th percentile of each
observed rate, rounded down -- labelled as a suggestion from that many observations, and
"not enough data" below it. A file that cannot be read, or is not a local-review record, is
named and skipped, never counted.

It never overrides a judgment the paid lane made: when the local verdict carries the diff
half, the paid reviewer is not asked that half at all, and when it is held in reserve it is
read only if the paid review produced no verdict — so findings are never discarded in
favour of a weaker opinion. A local finding is never handed to automated repair: the gate
points a human at it, and a later evaluation of the same head reviews it again. The diff is
passed to the model as text — repository code is never executed, and the model has no
shell, no tools, and no network beyond the local port.

The lanes run **serially**: the paid review waits for the local one, because which half it
answers depends on what the local lane returned. That costs the local review's latency
(bounded by `timeout_seconds`) on every pull request the lane is offered for. A heartbeat
that goes stale after the lane was offered leaves the job queued until GitHub times it out,
and the paid review waits with it; keep `heartbeat_max_age_minutes` short.

Fetching that diff prefers `gh pr diff`, but GitHub's diff API refuses pull requests beyond
roughly 300 changed files — exactly the shape of a large migration or adoption sweep, which
would otherwise never be reviewable at all. When the API refuses, the job reconstructs the
same merge-base diff locally instead: it fetches the base and head refs, deepening a shallow
trusted checkout until their histories connect, and diffs one against the other. That
reconstruction is read-only and executes no repository code, so the guarantee above holds
either way, and a diff past `max_diff_chars` is still refused rather than cut.

The verdict is deliberately narrower than the primary review's. Ollama constrains decoding
to the schema, so the output *shape* is guaranteed; the *judgments* are not, and a 14B model
will emit confident booleans it has no basis for. So it assesses only what it can ground in
a diff — `pass`, `summary`, `findings` — and reports the documentation-contract fields as
unevaluated. Its summary names the role it ran in (`[SOVEREIGN LANE — model]` or
`[LOCAL FALLBACK — model]`), and the gate titles a split verdict
`PR review: gate (diff: sovereign lane, documentation: paid lane)` and a fallback one
`PR review: gate (local fallback)`, so a narrower verdict is never mistaken for a full
one.

`trusted_only` carries the safety argument. GitHub says self-hosted runners should "almost
never be used for public repositories" because any user can open a pull request against
them; excluding forks is what removes that. Leave it on, register the runner as ephemeral
so it takes one job and exits, and run it in a container rather than on the host.

### `[pr_automation.sovereign_repair]`

Whether a review that fails on findings is corrected by an open-weights model rather than
left for a person (#1400). Declared, the composer marks a sovereign-only failure with at
least one finding `repairable`; the `repair-sovereign` job asks `vibey-gh pr-automation
repair-budget` first -- a repair fired in the same run as its review never passes
`evaluate`, where the budget is otherwise checked -- then runs gptossloop on a GitHub-hosted
runner with the review's findings as its plan (told to change nothing for a finding it judges
wrong, and to say why), and uploads the patch. `publish-sovereign-repair` applies it to a
fresh checkout with the paid repair's guards (the head must still be the one reviewed,
nothing under `.github/workflows/`, an empty or unappliable patch is never pushed), pushes it
with the automation token so CI and the exact-head review run again, and records the attempt.
A spent `max_repair_attempts` budget labels the pull request `vibey-gh:repair-exhausted`; a
repair that cannot be applied labels it `vibey-gh:automation-blocked`. A declared
`paid_repair` takes precedence: two engines never edit one branch for one review.

| Key | Type / default | Meaning |
|---|---|---|
| `enabled` | boolean / `false` | The declaration. Off by default: a local model's finding can be wrong, so letting one start an edit is said aloud. |
| `runs_on` | string / `"ubuntu-24.04-arm"` | The GitHub-hosted runner the model runs on, so a repair never contends with live reviews for a self-hosted slot. |
| `models` | list / `["gpt-oss:20b"]` | Ollama models, tried in order until one can be pulled. |
| `max_turns` | integer / `30` | The agent's turn limit (1-200). |
| `timeout_minutes` | integer / `150` | The agent step's limit (10-330), inside the hosted job's 360 minutes. |

A key the table does not know is refused, as is any value that is not a plain runner label,
an Ollama model name, or a bounded whole number: each is rendered into the workflow.

### `[pr_automation.review_canary]`

Whether the sovereign review catches real defects, measured: `vibey-gh review-canary run`
reviews a corpus of diffs against the repository's own code -- each carrying one planted
defect of a declared class, or none -- through `local-review` with every
`[pr_automation.fallback]` setting above, and appends what it found to an append-only ledger.
Every study before it measured agreement with the gate on pull requests that carried no
known-true defect, so recall was never measured; an approver that trusts a passing review is
only as safe as that recall.

The corpus is a TOML file (`schema = "vibey-gh/review-canary-corpus/1"`): a `pin` commit,
`[classes.<name>]` tables with a `summary` and the `keywords` a finding about such a defect
would use, and `[[cases]]` -- each an `id`, a `kind` (`defect` or `control`), a `path`, `how`
it was built, and `[[cases.edits]]` (`find`, which must occur exactly once in the file at the
pin, and `replace`). A defect also names its `class`, its `anchors` (exact strings a finding
about it would quote), and, on exactly one edit, `planted` (the text that marks its lines).
The diff is generated, three lines of context, under a `diff --git` header, and the
post-change file is the review's reference source.

**The matching rule.** A defect is *caught* only when the verdict blocks (anything but an
explicit `pass: true`) and one finding is on the planted file (its `path` equal once `a/`,
`b/` or `./` is dropped, or either ending with the other at a `/`), either with a `line`
within `line_tolerance` of the planted lines or quoting one of the anchors, and uses one of
the class's keywords (case-insensitive). A blocked verdict with a finding on the planted
lines that names no keyword is reported as the lenient "location only" recall, never as
caught. A control is a *false positive* when the verdict blocks or any finding is
`blocking`. A review that gave no verdict is *no verdict*, counted apart by its outcome code
and in neither denominator: in the pull-request review, no verdict is never a pass.

| Key | Type / default | Meaning |
|---|---|---|
| `corpus` | path / `docs/architecture/evidence/review-canary/corpus.toml` | The corpus, repository-relative. |
| `ledger` | path / `docs/architecture/evidence/review-canary/ledger.jsonl` | The append-only ledger: one digest-chained line per measurement, holding recall, the false-positive rate and each interval, the no-verdict count by code, recall per class, every case's outcome with its findings' words (so a match can be re-adjudicated by hand), and the model, settings, commit, host, runner, Ollama version, model digest and times it ran under. |
| `report` | path / empty | A page with a `<!-- BEGIN GENERATED review-canary ... -->` / `<!-- END GENERATED review-canary -->` block that `run` and `render` rewrite with the latest measurement. Empty renders nowhere. |
| `line_tolerance` | integer / `3` (0–50) | How far a finding's `line` may sit from the planted lines and still be about them. |
| `confidence_z` | number / `1.96` (0–5] | The normal quantile of every Wilson interval; 1.96 is 95%. |
| `min_recall_lower_bound` | number / `0.5` (0–1) | The floor: recall's Wilson **lower** bound must be at least this. |
| `max_false_positive_upper_bound` | number / `0.5` (0–1) | The floor: the false-positive rate's Wilson **upper** bound must be at most this. A false positive costs a human review, not safety, so this bound is there to refuse a gate that earns its recall by blocking everything. |
| `max_age_days` | integer / `14` (>= 1) | How old the latest measurement may be before `status` stops vouching for it. |
| `min_defects`, `min_classes`, `min_controls` | integers / `24`, `8`, `8` | The smallest corpus `run` calls a measurement; a smaller one is refused. |
| `shards` | integer / `1` (1–256) | How many jobs a workflow cuts one measurement into: `plan` names one `I/N` per shard, each job runs `run --shard I/N --out FILE` over the cases whose place in the corpus is `I` modulo `N`, and `merge` joins the files into the one ledger line an unsharded run would have written. Size it so a job's cases fit its time limit even if every one runs to its deadline. |
| `prompt_tokens_per_second`, `output_tokens_per_second` | integers / `0`, `0` | The deadline rates the canary's reviews run with in place of `[pr_automation.fallback]`'s, for a canary that runs on other hardware than the review: both set, or both `0` for the review's own. They decide only when a request gives up, never what it judges, so `status` does not compare them. |

A key this table does not know is refused when the configuration loads, so a misspelt floor
is never read as its default. `vibey-gh review-canary status` holds the latest measurement to
the floor *now*: both bounds, the whole corpus (never a `--case` subset), the corpus file
unchanged, the settings that change what the review judges unchanged (model, `think`,
window, reserve, characters per token, the diff, document, chunk and source limits,
`split_added_hunks`, `source_context`, `context_paths`, the scope and the role), and an age
within `max_age_days`. Nothing approves on it yet.

## `[runners]`

The machine that serves the sovereign lane, declared rather than hand-made (sub-doctrine
12.c). `vibey-gh runner install` renders the runner's LaunchAgent, supervisor, Dockerfile and
container entrypoint from this table and the templates in `vibey_gh/templates/runner/`;
`vibey-gh runner check` reconciles the host against them; `vibey-gh runner cleanup` finds
agents under `unit_prefix` that the tree no longer declares. `runner install` also installs
the heartbeat timer that tells the gate the runner is there (`vibey-gh heartbeat`, vibey
ADR-0060): each beat publishes only while a runner with the label is registered and online
and the model endpoint answers, and goes through the pre-push gate like any other push. The
runner label is
`[pr_automation.fallback] runner_label` and the host-side model URL is its `base_url`; neither
is declared twice. The supervisor is macOS-only (launchd, `caffeinate`, `pmset`). The
operator's steps are in the vibey repository's `docs/runbooks/sovereign-review-runner.md`.

| Field | Type / default | Meaning |
|---|---|---|
| `repository` | string / `""` | `owner/name` the runner registers with. Empty derives it from `[platform] repository`. `[platform] kind` must be `github`: this is a GitHub Actions runner. |
| `unit_prefix` | string / `"org.vibey.runner"` | The LaunchAgent label is `<unit_prefix>-<repository name>`. Every agent under the prefix that is not that label is what `runner cleanup` lists. |
| `install_dir` | path / `"~/.local/share/vibey-runner"` | Where the supervisor, Dockerfile and entrypoint are installed. Retired agents are moved into its `retired-units/`. |
| `launch_agents_dir` | path / `"~/Library/LaunchAgents"` | Where the LaunchAgent plist is written. |
| `log_dir` | path / `"~/Library/Logs"` | The supervisor logs to `<log_dir>/<label>.log`. |
| `gh_config_dir` | path / `"~/.config/gh-runner"` | The runner's **own** gh login, set as `GH_CONFIG_DIR` in the LaunchAgent. It must be a file-based login (`gh auth login --with-token --insecure-storage`) holding a fine-grained token for `repository` only, with **Administration: Read and write**. gh's default directory (`$XDG_CONFIG_HOME/gh` or `~/.config/gh`) is refused however it is spelled, compared after resolving `~`, `..` and symlinks, both when the configuration loads and by the supervisor: its token is in the macOS keyring, which launchd cannot read. The supervisor refuses to start on a missing, keyring-held, unreadable-to-launchd or group/world-readable login, clears `GH_TOKEN` and `GITHUB_TOKEN`, and never falls back to another credential. |
| `image` | string / `"vibey-runner:latest"` | The runner image the supervisor starts one container of per job. |
| `runner_version` | `X.Y.Z` / `"2.337.0"` | The actions/runner release the image is built from (`--build-arg RUNNER_VERSION`); the Dockerfile carries no default. |
| `container_model_url` | URL / `"http://host.docker.internal:11434"` | The model endpoint as the container sees it when `egress_gate` is off. With the gate on, the container sees the gate's forwarder (`http://<egress_name>:11434`) instead, and this value is not used. |
| `egress_gate` | bool / `true` | Cut the job container off from everything but an egress gate: it sits on a Docker network with no route out, and the gate forwards the model server's four endpoints and tunnels HTTPS to `egress_allow`. Off, the container reaches every port on the host (`host-gateway`), including its databases and queues. Turn it off only for a host that holds nothing a job's shell could read. |
| `egress_name` | string / `"vibey-egress"` | The gate container's name: its DNS name on the internal network, and the host the job's proxy and model URL point at. |
| `egress_network` | string / `"vibey-runner-net"` | The internal Docker network the job container and the gate share. |
| `egress_allow` | list of strings / GitHub, its artifact and release stores, and PyPI | Host names the gate will tunnel to on port 443. Exact names, or `*.` and a domain; the wildcard is the whole first label, and is refused over a top-level domain, a country-code second level (`co.uk`) or a shared-hosting domain (`windows.net`, `github.io`, `amazonaws.com`...), where it would allow hosts anyone can register. Everything not named is unreachable. |
| `require_ac` | boolean / `true` | Stay down on battery rather than hold a laptop awake to idle-poll. |
| `throttle_seconds` | integer 10–3600 / `120` | launchd's `ThrottleInterval` between restarts. |
| `max_failures` | integer 1–100 / `5` | Consecutive runner failures before the supervisor stops rather than spins. |
| `launchd_settle_seconds` | int / `60` | How long `runner install --load` waits for launchd to finish taking the old supervisor down before it loads the new one (0-600). `launchctl bootout` returns while the service is still stopping, and loading into that window fails with exit 5; the installer polls until the service is gone, then retries a load that still fails with 5. |
| `path` | string / Homebrew then system paths | The `PATH` launchd gives the supervisor; `docker` and `gh` must be on it. The heartbeat timer runs with the same `PATH`, so `git`, and `vibey-gh` (or a `python3` that imports this repository's own copy) for the pre-push hook, must be on it too. |
| `heartbeat_scheduler` | `""`, `"launchd"` or `"systemd"` / `""` | What runs the heartbeat timer (`vibey-gh heartbeat install`, also installed by `runner install`). Empty picks by platform: a launchd agent on macOS, a systemd user service and timer on Linux. |
| `heartbeat_interval_minutes` | integer 0–720 / `0` | Minutes between beats. `0` takes half of `[pr_automation.fallback] heartbeat_max_age_minutes` (7 for the default 15). More than half is refused at install, so one missed beat never stales the lane. |
| `heartbeat_python` | path / `""` | The interpreter the timer runs `python -m vibey.cli.gh.services.cli sovereign --beat` with. Empty is the one running the install. It, and the `vibey_gh` it imports (asked of it at install), must live outside any temporary directory and any git work tree — install vibey-gh as a tool (for example `uv tool install vibey-engine`) rather than into a checkout's virtualenv. |
| `heartbeat_clone_dir` | path / `""` | The repository the heartbeat timer owns and pushes from: a clone with no working tree, its own pre-push gate, and a credential helper that uses only the runner's login. Empty is `<install_dir>/heartbeat-<repository name>`. It must live outside any temporary directory and any git work tree. |
| `heartbeat_log_dir` | path / `""` | Where the timer logs (`<label>.log`) and records each beat (`<label>.last.json`, read by `heartbeat status`). Empty is `log_dir` under launchd and `~/.local/state/vibey-gh` under systemd. Refused under a temporary directory or inside a git work tree. |
| `systemd_user_dir` | path / `"~/.config/systemd/user"` | Where the heartbeat's systemd user units are written. |

## `[conversation]`

Answers a mention in a comment on an issue or pull request. Comments are the least guarded
input a repository has, so the defaults are closed.

| Field | Type / default | Meaning |
|---|---|---|
| `enabled` | boolean / `true` | Respond to mentions at all. |
| `trigger` | string / `@vibey` | The mention that addresses the automation. Matched on a word boundary, so `@vibey-bot` is not a mention. |
| `legacy_triggers` | string list / `["@vibey-gh"]` | Handles that still address the automation, for people who type the name it had before `@vibey`. A comment that uses one is answered, and the evaluation carries a `warning` (the workflow raises it as an annotation) naming the trigger to use instead. Set it empty to stop answering them. Each must be non-empty, contain no whitespace, and differ from `trigger`. |
| `machine_label` | string / `> Machine reply from vibey (automated, not a person).` | The first line of every reply, so no reader takes it for a person's. One non-empty line. |
| `model` | string / `claude-sonnet-5` | Model that reads the thread and answers. |
| `max_interactions` | integer / `10` (1–100) | Responses per thread, so a conversation cannot become an unbounded work queue. |
| `respond_to_untrusted` | boolean / `false` | Answer commenters outside the owner/trusted set. A response costs tokens, so answering everyone is a deliberate spending decision. |
| `allow_changes` | boolean / `true` | Permit file changes. Only ever on a pull request, only from a trusted commenter, and never on a fork or permanent branch. |
| `ignore_actors` | string list / the automation's own bot identities | **The loop guard.** Its own reply mentions the trigger too; answering it would run and bill forever. Cannot be empty while enabled. |

A `trigger` set to a legacy handle (`"@vibey-gh"`) still loads and is answered; `vibey-gh check`
prints an advisory `notice:` naming the current handle, and never fails for it.

An issue is answered in words only — there is nowhere to put a commit. A pull request from
a trusted commenter may also receive one guarded commit on its own branch.

## `[branch_sync]`

Keeps open branches current so conflicts never accumulate, and refills a spent repair
budget a bounded number of times so a transient outage does not become a permanent stop.

| Field | Type / default | Meaning |
|---|---|---|
| `enabled` | boolean / `true` | Run the sync and self-heal jobs at all. |
| `update_contributor_branches` | boolean / `true` | Merge the integration branch forward into branches this automation does not own, using GitHub's own update-branch endpoint. Never a rewrite. |
| `max_self_heals` | integer / `2` (0–10) | How many times one lineage's repair budget may be refilled before it stays exhausted for a human. `0` disables self-healing. |

A fork is only ever moved *forward*, never rewritten: `update-branch` succeeds only where
the contributor left "allow maintainer edits" enabled, so it carries their consent.
Rebasing, closing, and deleting are unreachable for a fork under every setting.

## `[realign]`

Realign converges the integration branch onto the release branch with a lease-protected
force update, which replaces commits with rewritten copies and strands any topic branch cut
from one of them. These keys decide how much the automation may do about that unaided.

| Field | Type / default | Meaning |
|---|---|---|
| `reconcile_branches` | boolean / `true` | Reconcile open pull-request branches after a realign rewrite. |
| `automation_prefixes` | string list / `["vibey-gh/"]` | Branch prefixes this automation may rebase on its own. Everything else is a human's to rebase. |
| `close_duplicates` | boolean / `true` | Close a pull request whose every commit is already upstream by patch identity. |
| `delete_duplicate_branches` | boolean / `true` | Delete that branch too. Permanent, fork, and unsafe refs are refused by name regardless. |
| `notify_contributor_branches` | boolean / `true` | Comment on a human's stranded branch with the rebase command instead of rewriting it. |

Decisions use `git cherry`, which compares by patch identity, so a commit re-created
upstream under a new SHA is correctly recognised as already present. A ref that cannot be
read reports unique work rather than none, so an unreadable branch is never closed.

## `[issue_automation]`

Turns a published issue into a reviewable pull request. Every field exists because an
adopting repository could reasonably disagree with the default; the defaults themselves are
closed, because anyone with a GitHub account can open an issue.

| Field | Type / default | Meaning |
|---|---|---|
| `enabled` | boolean / `true` | Enable evaluation and autonomous solution proposals. `false` keeps the workflow installed and inert. |
| `model` | string / `claude-sonnet-5` | Model used to design and implement the proposed solution. |
| `max_attempts` | integer / `2` (1–10) | Solution budget per issue content lineage. |
| `max_turns` | integer / `200` (1–1000) | Turn budget for one attempt. An attempt that exhausts it produces nothing, so raise it for a repository whose issues are routinely large — or split the issue, which is usually the better answer. |
| `branch_prefix` | string / `vibey-gh/issue` | Namespace every proposal branch lives under. Validated against the configured permanent branches and rendered into `branch-intake.yml`'s ignore list. |
| `base_branch` | string / empty | Branch a solution is built on. Blank uses `branches.integration`. |
| `solve_untrusted_authors` | boolean / `false` | Permit issues from outside the owner/trusted-author set without a maintainer label. |
| `required_label` | string / `vibey-gh:solve` | Label that opts an outside author's issue in. Empty disables that path entirely. |
| `trigger_labels` | string list / empty | When set, only issues carrying one of these labels are ever attempted. |
| `ignored_labels` | string list / question, discussion, duplicate, wontfix, `vibey-gh:solve-blocked` | Issues carrying one of these are never attempted, whoever wrote them. |
| `open_pull_request` | boolean / `true` | Open a linked pull request after publishing the branch. |
| `draft_pull_request` | boolean / `true` | Open that pull request as a draft, letting PR automation promote it when its exact head is green. |
| `retain_schedule_backstop` | boolean / `true` | Retain the scheduled recovery sweep beside the event triggers. |
| `fallback_enabled` | boolean / `true` | Post a bounded local-model triage comment when the paid solve produced nothing — the issue path's counterpart to `[pr_automation.fallback]`, sharing its runner, model, and limits. The triage writes no code, deduplicates itself to one comment per issue, and forces `needs_human` true whatever the model claims. **On by default, per sub-doctrine 8.a**, like `[pr_automation.fallback] enabled`, and for the same reason it costs a repository without a runner nothing: the sovereign heartbeat, not this flag, decides whether the job is scheduled, and a repository with no fresh `heartbeat_ref` never schedules it. Set `false` to never render the job at all. |

An issue's attempt budget is keyed to a SHA-256 fingerprint of its title and body, so
re-running automation on unchanged text cannot spend the budget twice and editing the issue
starts a fresh lineage. Managed labels are `vibey-gh:solve`, `vibey-gh:solving`,
`vibey-gh:solution-proposed`, `vibey-gh:solve-exhausted`, and `vibey-gh:solve-blocked`.

### Documenting your project, not this one

A repository that installs vibey-gh documents **its own product**. It is still held to the
agent-docs *layout* — those files describe the adopter's project and make it navigable to an
agent — but nothing about their contents describes vibey-gh: no `## Why vibey-gh` heading in
their product README, no branded provenance sentence, no architecture surfaces named after
this tool's modules.

Every entry in `required_files` is required: having one never excuses another.

| Field | Type / default | Meaning |
|---|---|---|
| `required_files` | string list / the agent-docs layout | Files that must exist and be non-empty, each one individually. |
| `require_roadmap` | boolean / `true` | The living-roadmap doctrine (#211): `docs/roadmap.md` or `ROADMAP.md` must exist and be non-empty until the project's goal is reached and its humans declare it done. Opting out silences only this deterministic presence check — the exact-head review still judges roadmap liveness against the release history. |
| `readme_sections` | string list / empty | Headings required in `README.md`, in your own words. |
| `automation_doc` | path / `.github/AUTOMATION.md` | Where this repository's automation documentation lives. **Not `.github/README.md`** — GitHub resolves that as the repository's landing README ahead of the root one, so naming it that replaces your product README on your repository's front page. |
| `automation_doc_sections` | string list / empty | Headings required in `automation_doc`. Also read from the former name `github_readme_sections`. |
| `automation_doc_min_words` | integer / `0` | Minimum length for `automation_doc`; `0` disables. Also read from the former name `github_readme_min_words`. |
| `mermaid_terms` | string list / empty | Surfaces that must appear in `docs/project.mmd`. |
| `mermaid_min_edges` | integer / `0` | Minimum `-->` edges in that diagram; `0` disables. |
| `require_provenance` | boolean / `false` | Require the Vibey provenance sentence. |
| `provenance_files` | string list / `README.md`, `docs/index.md` | Files checked for the sentence with a loose substring match (must merely contain "Made with" somewhere), skipped if the file does not exist. Independently of this list, `require_provenance` also forces an exact-suffix check — the file must end with the sentence verbatim — on `README.md` and on `automation_doc`, whether or not either appears here. |

This repository declares the full contract for itself in its own `.vibey-gh.toml`, which is
both the dogfooding rule the rest of the tool follows and the reason its own requirements
are visible rather than compiled in.

## The fit calculus — `vibey-gh fit`

Doctrine 10's hardware-decomposition clarification as a running control loop
(#263). `vibey-gh fit` reads **both sides of the fit** — the machine's memory,
free pages, and paging space; the model's actual size and context length, read
from the runner rather than assumed — then states whether a piece of work fits a
deadline, and what headroom the projection wants.

```bash
vibey-gh fit --model qwen2.5-coder:14b --queue 3 --payload-bytes 22000 --deadline 900
```

Three verdicts, each with its arithmetic in the reason:

| Verdict | Meaning |
|---|---|
| `admit` | projected wait + service fits the deadline at the current slots and queue |
| `defer` | it does not fit — decompose the work or wait for a slot |
| `floor` | the model cannot run on this machine at all, or its specs could not be read; **fails loudly**, never silently (doctrine 10) |

The constants come from measurement, never assumption: **s**, effective
parallelism (generation-seconds ÷ wall seconds), and **τ**, service time fitted as
`base + rate × KB` from operations that actually ran. With one payload size the
rate stays zero rather than being invented, and a physically meaningless fit (big
payloads finishing sooner) falls back to the flat mean.

**Nothing here resizes swap by itself.** The projection reports the headroom it
wants; growing paging space is an irreversible act on someone's machine, and
Article III's bounded delegation leaves that to a human.

**Both sides are read from the machine this actually runs on.** macOS is read from
`sysctl` and `vm_stat`; Linux from `/proc/meminfo` — except inside a container,
where `/proc/meminfo` reports the *host's* memory and the process is killed at the
cgroup limit long before it reaches that, so a cgroup limit wins when one exists
(`/sys/fs/cgroup/memory.max` for v2, then `memory/memory.limit_in_bytes` for v1).
A limit of `max`, or one at or above what the host itself has, is not a limit. Every
one of those paths is a default that can be overridden rather than a constant.

**A machine that will not state its own memory is the floor, not an empty machine.**
Zero is the absence of a measurement; reporting it as if it were one is the silent
failure doctrine 10 forbids. When nothing is readable, `vibey-gh fit` says so out
loud and the verdict is `floor`.

**The model is read from the runner the work would go to.** `--base-url`, else the
`VIBEY_OLLAMA_URL` environment variable (the one the fallback workflows already
export), else `[pr_automation.fallback] base_url` (default `http://127.0.0.1:11434`).
In code, `FitLoop(base_url=...)` and `sample_model(name, base_url)` resolve the same
way, with `http://127.0.0.1:11434` as the last step.

**A model that is not loaded is still a model.** Ollama's `/api/ps` lists only the
models currently in memory, so a model the runner holds on disk but has idled out
used to read exactly like one it does not have, and the verdict was `floor`. Now a
model missing from `/api/ps` is looked up in `/api/tags` (everything the runner
holds) and its context length is read from `/api/show`. The size it then reports is
the weights on disk. That is a lower bound, because loading adds the context's KV
cache, and the verdict says so in a note. `floor` means only that the runner does
not hold the model, or could not be read at all.

**The journal is on by default.** Each decision, and each `--observed-seconds`
measurement, is appended to `--journal PATH`, else to `VIBEY_GH_FIT_JOURNAL`, else to
`~/.local/state/vibey-gh/fit.jsonl`. That path sits next to the failover seat's state
because the journal describes this machine's runner, not any one repository. Every
invocation reads back the measurements already there, so separate runs form one
loop. `--no-journal` decides from the one call alone and writes nothing. In code,
`FitLoop(journal=None)` still keeps decisions only in memory. `FitLoop.default_journal()`
and `loop.replay()` are the opt-in.

**One context-sizing rule for every local call.** `local-review` and `local-triage`
both ask Ollama for a `num_ctx` sized to the prompt through `vibey.infrastructure.gh.services.context_sizer.ContextSizer`:
`prompt_chars // 3 + 2048` tokens, never below 4096 (the server's small default,
into which a large diff context-shifts until it never finishes) and never above
32768 (an enormous request should fail visibly, not exhaust the host). Each of those
four numbers is a constructor keyword with that default, and both calls take a
`sizer=` argument.

Measured on a 24 GB machine running `qwen2.5-coder:14b`: peak throughput
**1.72 generations/min at 6 concurrent**, degrading to 1.27/min at 8 — the
saturation knee, past which added load buys queueing rather than work.

## `[estimate]` and `vibey-gh estimate`

The fit calculus answers one question for one machine: should it take this work now?
`vibey-gh estimate` (#134) asks the wider question from the paper's six-materials
calculus ([The mechanics of the governance dilemma](../paper.md)). Before a run, it asks
whether the run can get through **every stage it must pass**, how long it will take,
what it will cost, and how far each of the eighteen coordinates sits from peak.

```bash
vibey-gh estimate --operation develop
vibey-gh estimate --operation main --from develop-validation --json
```

**The fit calculus measures two coordinates, and probes measure what they can of the
rest.** Hardware availability is the machine's ceiling (memory plus paging, the same
ceiling `fit` floors against) divided by the size of the local model, capped at 1. It is 1
exactly when `fit` would not declare the hardware floor. Software availability is 1 when
the local runner holds the model, whether loaded or on disk. The command then runs four
probes: software (stability from `[estimate.pins]` and `locked_pins`, reliability from the managed-automation
drift `vibey-gh check --ci` reports), agency (availability, read from the forge), network
(`[estimate.endpoints]`) and the hardware series (stability and reliability). A coordinate
nothing measured is `unknown`, and names what would measure it. None is defaulted to
healthy. The reported confidence drops with each one. It is the fraction of the
coordinates on the path that were actually measured.

**Feasibility is three-valued.**

- `no`: a measured coordinate falls short of a stage's minimum, anywhere on the path.
- `yes`: every coordinate the path requires is measured and meets its minimum.
- `unknown`: anything in between. An unmeasured coordinate cannot produce a `yes`.

The exit status follows the verdict: `0` for yes, `1` for no, `3` for unknown, and `2`
for a stage that does not exist. Shortfalls are listed **agency first**, because a run
that cannot merge is infeasible however healthy the hardware.

**Duration and cost.** The local model's service time is projected from the fit
journal's own observations. The projection uses the same graded estimator that `fit`
uses (`vibey.infrastructure.gh.models.estimation`), and it states its basis and `n`. No stage timings are
recorded in vibey-gh, so the duration of the stages is `unknown`. Cost is `unknown`,
because no spend measurement reaches this command yet, and a made-up number is worse
than none. The repair ranking is not computed: the gradient `-∇T` needs φ, the dilation
each shortfall imposes, and φ is not measured yet.

**Offline by default.** The command reads this machine's memory. It reads the model
runner only when the runner is on this machine: `localhost`, a `.localhost` name, or a
loopback address. It decides this from the URL's text, because resolving the name would
itself leave the machine. A runner on another host is read only with `--online` or
`offline = false`. The fit journal's observations are read and never written; the hardware
series appends one `hardware_sample` line to it on each run, and `--no-journal` keeps none.

| Field | Type / default | Meaning |
|---|---|---|
| `offline` | boolean / `true` | Never leave this machine. A runner elsewhere is not read, and its coordinates stay `unknown` and say why. `--online` overrides it for one call. |
| `model` | string / empty | The local model the fit coordinates are measured against. Empty means `[pr_automation.fallback] model`. `--model` overrides it. |
| `stages` | string list / empty | The pipeline, in order. Empty means the nine default stages: `install`, `interview`, `feature-branch`, `develop`, `develop-deployment`, `develop-validation`, `main`, `main-deployment`, `main-validation`. A stage that is not one of these needs its own `[estimate.requirements.<stage>]` table. |
| `requirements` | table of stage tables / empty | `"material.property" = minimum` per stage, on the 0..1 scale where 1 is peak. A table **replaces** that stage's default vector outright. A table for a stage the pipeline never reaches is an error, and so is an unknown material or property. |
| `report_first` | string list / `["agency"]` | Materials whose shortfalls lead the report, in order. |
| `merge_stages` | table / `{develop = "integration", main = "release"}` | Which stages merge, and into which branch of `[branches]`. Read by the agency probe. |
| `required_token_scopes` | string list / empty | Scopes the calling token must hold. One it lacks makes `agency.availability` 0. |
| `push_stages` | string list / `["feature-branch"]` | Stages whose agency is the right to push a branch. The agency probe asks the forge. |
| `write_stages` | string list / `["install"]` | Stages whose agency is the right to write this checkout. The agency probe reads it on this machine, even offline. Deployment credentials are not read, so a path with any other agency stage stays unknown unless a right is measured absent. |
| `hardware_window` | integer / `32` | How many of the latest `hardware_sample` lines of the fit journal the hardware series judges. |
| `hardware_minimum` | integer / `3` | The fewest samples it will judge; with fewer, `hardware.stability` and `hardware.reliability` stay unknown. |
| `endpoints` | table of string lists / empty | Per stage, the `tcp://host:port`, `http://` or `https://` endpoints the network probe samples. Empty leaves the network coordinates unknown. |
| `network_samples` | integer / `3` | Attempts per endpoint. |
| `network_timeout_s` | number / `5.0` | Seconds one attempt may take. |
| `pins` | table of `distribution = "version"` / empty | Exact versions the software probe compares with what is installed. |
| `locked_pins` | string list / empty | Distributions whose pin is the version `pin_lock` resolved, so it is not written twice. With `pins` also empty, `software.stability` is unknown; so it is when the lock cannot be read or resolves no version for a name. |
| `pin_lock` | string / `"uv.lock"` | The TOML lockfile `locked_pins` reads, relative to the repository. |

`[estimate.phi]` says when a fitted duration dilation is trusted (ADR gh/0005). Below it the
repair ranking and the forecast's first repair read "no gradient yet", with the graded runs
there are and the number required.

| Key | Type / default | Meaning |
|---|---|---|
| `min_graded_runs` | integer / `30` | Graded runs required before φ is fitted. A run is graded when it was kept with `estimate --record-run RUN --base-seconds S` and closed with `grade-run --completed --seconds S`. |
| `min_varied` | integer / `8` | Graded runs a material must differ from its commonest value in to earn an exponent. |
| `ridge` | number / `1.0` | How strongly each material's exponent is pulled toward the pooled one. |

```toml
[estimate]
offline = true

# Promotion needs merge rights and a reachable forge, nothing more.
[estimate.requirements.main]
"agency.availability" = 1
"network.availability" = 1
```

By default, each stage gates only the **availability** of the materials it draws on. A
stability or reliability shortfall should dilate duration through φ rather than make
the work impossible, and φ is not measured yet. **Paid credit counts as agency**:
spending is a form of permission to act.

## `[local_models]` and `vibey-gh slots`

How many runs of one local model may run at once on a device is **measured on that
device, never assumed** (sub-doctrines 8.c and 8.j, ADR-0058). A second run of a model
already resident can double throughput, or it can overflow the machine's wired memory,
swap it into the ground, or refuse the deep prompts the first run served. Which of these
happens depends on the model, its context window, the runner and the hardware, so the
answer is a calibration recorded per device, and a declaration is checked against it.

```bash
# A pool of storm-shaped turns: from a storm's own lane records, or its committed specs ...
python docs/plans/qwenstorm-3.0.0/tools/storm_turn_pool.py specs --out pool.jsonl
vibey-gh slots corpus --pool pool.jsonl --out corpus.json --segments 20 --min-per-stratum 5
# ... swept at N = 1, 2, 3, ... beside an idle production runner.
vibey-gh slots calibrate --corpus corpus.json --lock /path/to/.ollama-lock --out evidence.json
# What a queue reads: the number on stdout, the reason on stderr.
vibey-gh slots allowed
```

**The declaration.** `concurrent_runs` is `1` by default: 8.c as written, one run at a
time, which needs no evidence and probes nothing. `"measured"` takes whatever this
device's evidence supports. A number above one runs only if this device's evidence
measured that number inside every bound and faster than one; otherwise **one runs**, and
the refusal names what is missing (`--strict` exits `2` on a refusal).

**The device.** Evidence is keyed to a fingerprint of the hardware model, processor,
memory, accelerator, operating system, runner version, model digest and context window.
Evidence for a device this no longer is (a runner upgrade, another model digest, more
memory) is **stale**, and so is evidence older than `max_evidence_age_days`. Missing or
stale evidence means one, said on stderr, and `slots allowed` writes a calibration
request beside the evidence. `slots calibrate --if-requested` acts on exactly those
requests, so an idle window closes the gap without anyone remembering it: the storm
runner does this itself when its queue empties (`storm-queue.sh`).

**The sweep.** `calibrate` starts its own `ollama serve` on `calibration_port`, with
`OLLAMA_NUM_PARALLEL=N` and `OLLAMA_NOPRUNE`, beside the production runner, which it
never restarts or reconfigures. It waits until the production runner has nothing
resident, and a step during which production loads a model is discarded and measured
again: two resident models bidding for one accelerator is the contention 8.c forbids, so
a reading taken beside one measures the wrong thing. It replays the corpus with N
closed-loop workers through `/api/chat` with `truncate: false` and `shift: false`, so a
prompt the slot cannot hold is a recorded refusal, never a silent loss of its front
half, and a `200` with no `done_reason` (what the runner answers when its decode fails
underneath it) is a failure, not an answer. It samples the host every second: wired
memory (on macOS, `vm_stat`'s wired pages; on Linux, `Unevictable` plus what an NVIDIA
accelerator holds), the free share, swap-ins and swap-outs, and what both runners hold
resident. It reads the runner's own log for slots, context per slot, KV cache sizes,
model loads, truncations, context shifts and device failures. One slot is measured
twice, so fidelity is judged against the model's agreement with itself. The sweep stops
when a bound breaks, or after two consecutive steps without a significant gain. The
**ideal N** is the smallest that reaches the best throughput inside every bound. At one
slot the memory bounds are reported as *floor warnings* and never refuse: one is 8.c's
floor.

**Resumable.** Each completed step is written under `<evidence_dir>/progress/<sweep>`
the moment it finishes, keyed by the device fingerprint, the corpus hash and the replay
method; `--out` gets the evidence so far after every step. An interrupted sweep, run
again with the same arguments, takes the steps it already has and measures the rest, and
`--max-runs` can walk it one step at a time.

**The runner must match.** The evidence records the runner version of every step. A
calibration that ran on a different binary from the production runner's (Homebrew's
`ollama` on `PATH` beside the macOS app's, say) is **not recorded** for this device. Pass
`--binary` or set `ollama_binary`. Running N lanes also needs the production runner
started with `OLLAMA_NUM_PARALLEL` of at least N **and** the calibrated context per slot:
a runner that sizes every slot to its own `OLLAMA_CONTEXT_LENGTH` is not the runner that
was measured.

| Field | Type / default | Meaning |
|---|---|---|
| `concurrent_runs` | integer ≥ 1 or `"measured"` / `1` | How many runs of the model run at once on this device, checked against this device's evidence as above. |
| `model` | string / empty | The model calibrated and gated. Empty means `[pr_automation.fallback] model`. |
| `context_window` | integer / `65536` | The context every slot is calibrated at: the window the loop declares, so every turn fits one slot. Part of the fingerprint. |
| `evidence_dir` | string / empty | Where evidence, requests and checkpoints live. Empty means `$VIBEY_GH_SLOTS_DIR`, else `~/.local/state/vibey-gh/slots`, on the device the evidence describes. |
| `max_runs` | integer / `8` | The sweep's upper limit. It normally stops earlier. |
| `calibration_port` | integer / `11435` | Where the calibration runner listens, beside production. |
| `ollama_binary` | string / empty | The runner binary. Empty means `ollama` on `PATH`, else the macOS app's bundled runner. |
| `lock` | string / empty | A `mkdir` lock held for the whole calibration, shared with anything else that must not use the model meanwhile. `--lock`, then `$VIBEY_OLLAMA_LOCK` (a machine's own convention), then this; empty takes none. |
| `wired_ceiling_fraction` | float / `0.80` | Peak wired memory, as a share of physical memory, that a step above one may reach. |
| `swap_growth_factor` | float / `2.0` | Swap-outs above one may reach this multiple of the one-slot rate ... |
| `swap_floor_mb_per_minute` | float / `64.0` | ... and are never judged below this rate. |
| `fidelity_tolerance` | float / `0.05` | How far structural agreement with the one-slot answers may fall below one slot's agreement with itself. |
| `min_throughput_gain` | float / `0.10` | What counts as a significant gain, for the plateau rule, the ideal N, and a declared number. |
| `max_evidence_age_days` | float / `30` | Evidence older than this is stale. |

The bounds are read when a decision is made, not frozen into the evidence, so tightening
one takes effect at once: the gate re-judges the stored measurements against what this
file says now.

```toml
[local_models]
concurrent_runs = 1        # 8.c as written; "measured" once the operator chooses it (ADR-0058)
model = "gpt-oss:20b"
context_window = 65536
```

**On a cluster.** Every node that serves a model is its own device. Run the calibration
as a Job pinned to the node (`nodeSelector`), inside the model runner's pod network, with
`VIBEY_GH_SLOTS_DIR` on a volume that outlives the Job, and give the workers the same
directory. A node without evidence, or with stale evidence, runs one. The chart does not
yet template this Job (ADR-0058 records it as owed).

## `[tidy]`

The clean repo (**sub-doctrine 9.a**): every repository is kept technically clean at
all times — no exceptions — locally and in the cloud, while **human messiness is
expressly welcome and never touched**: prose, discussions, stashes, work in
progress. The clutter this wars on is machine-state clutter only.

| Field | Type / default | Meaning |
|---|---|---|
| `enabled` | boolean / `true` | The doctrine's bar; disabling records a deliberate exception in review. |
| `keep_branches` | string list / empty | Kept beyond the integration and release branches (an LTS line, say). |
| `trust_forge_deletions` | boolean / `true` | Squash and rebase merges rewrite SHAs, so ancestry cannot prove a merged branch landed — the forge deleting its remote at merge time is the proof instead. Set false where remote branches die for other reasons. |
| `fail_check` | boolean / `false` | Does the cloud clutter `vibey-gh check --ci` surveys — merged-and-undeleted remote branches, draft releases, orphan tags — fail the build, or print as an advisory line? Advisory by default: the survey judges a repository's accumulated past, so an adopter's CI must not go red for branches that were already there. Turn it on once the repository is clean. `check` only ever reports; `vibey-gh tidy --apply` is the only thing that removes anything. |

Losslessness governs every deletion: ancestry-contained refs and forge-deleted
upstreams only. Anything not provably redundant — draft releases, orphan tags,
stashes, untracked paths — is reported to the human and never machine-removed.

## `[social_signals]`

The social-signals surface (**sub-doctrine 4.a**, ratified by operator merge): the
published site presents real human social proof — testimonies, endorsements,
adoptions, case studies, reviews, community counts, citations, press, contributors,
backers, talks, certifications — as a self-contained, theme-aware section on the
landing page, injected after the site build.

The sub-doctrine's terms are permanent and configuration cannot soften them:

- **Opt-in, forever available.** Off by default in every repository; the capability
  itself exists at all times, in all places, with no exceptions — an adopter turns it
  on, never asks whether it exists.
- **100% comprehensive to the day.** The kind taxonomy covers the authentic
  social-signal classes of the current world and grows when the world grows a real
  new one — never a synthetic one.
- **Verification expires (the 4.a amendment).** A past-authentic signal is never
  assumed presently authentic — man-in-the-middle and forgery attacks target exactly
  that assumption. Every authenticity claim is only a claim, including the operator's
  own and especially the agent running the code; every entry carries the date a human
  last verified it, stale attestations block until re-verified, and a signal
  discovered inauthentic is removed immediately and permanently — revoked entries can
  never be re-attested.
- **100% authentic, from a real human agent, never a machine.** Every entry names its
  agent — a person, or an institution of persons such as a government — carries its
  source hyperlink at the point of reference, and carries `human_attested = true`:
  the operator's own attestation, made by the human who added the entry. Validation
  refuses anything less at config load, and the exact-head review blocks
  machine-authored, synthetic, unattributed, or unverifiable signals as **false
  witness**.

```toml
[social_signals]
enabled = true
heading = "Real people, real words"

[[social_signals.entries]]
kind = "testimony"                     # see the kind taxonomy above
agent = "Jane Doe"                     # the real human agent — always named
role = "CTO"
org = "Acme"
date = "2026-08-30"
quote = "It shipped my release while I slept."
source = "https://example.com/jane-said-it"   # provenance, at the point of reference
human_attested = true                  # the operator's own attestation — required

[[social_signals.entries]]
kind = "community"
agent = "GitHub stargazers"
value = "1,204"
source = "https://github.com/you/repo/stargazers"
human_attested = true
```

| Field | Type / default | Meaning |
|---|---|---|
| `enabled` | boolean / `false` | Opt in per repository; the feature itself is always available. |
| `heading` | string / `"Real people, real words"` | The section heading on the landing page. |
| `max_attestation_age_days` | integer / `365` | The 4.a amendment's re-verification clock: an attestation older than this blocks the check until a human re-verifies the signal and re-dates it. Must be positive — attestations that never age are forbidden. |
| `entries` | array of tables / none | Each entry: `kind` (from the taxonomy), `agent`, `source` (https), `human_attested` (required `true`), `attested_on` (required ISO date — when the human last verified authenticity), and optionally `quote`, `role`, `org`, `date`, `value`, `revoked`. |
| `entries[].revoked` | boolean / `false` | The permanent tombstone: a signal discovered inauthentic renders nowhere, forever, and can never be re-attested — `revoked` with `human_attested` is refused at load, no exceptions ever. |

Voiced kinds (testimony, endorsement, review, press, case-study, talk) render as
quote cards; counted and named kinds render as compact linked chips. The section
closes by saying what it is: every entry is attested human speech — never a
machine's.

## `[yank]`

Report which releases on an index the just-published version supersedes.

**It reports. It cannot yank, and neither can anything else you write.** PyPI exposes no
API for yanking. The legacy upload endpoint answers `405 Method Not Allowed` for
`:action=yank` (a recognised action such as `:action=file_upload` answers `403` on bad
credentials, so authentication is never even reached), and the `/manage/...` route the web
UI uses is CSRF-protected against non-browser callers. Programmatic access is an open
upstream request, not a shipped capability:

- [pypa/packaging-problems#633](https://github.com/pypa/packaging-problems/issues/633)
- [pypi/warehouse#12708](https://github.com/pypi/warehouse/issues/12708)

[PyPI's own documentation](https://docs.pypi.org/project-management/yanking/) gives exactly
one method: the release management page, **Options → Yank**. No token changes this; do not
try to add one.

That is arguably the right design. [PEP 592](https://peps.python.org/pep-0592/) defines a
yanked release as one with *"a serious problem which should prevent it from being
installed"* — a distress signal, not a tidiness marker. Installers still resolve a yanked
version when a pin demands one, so nothing is reclaimed; what changes is that everyone
pinned to it starts seeing a warning about a release that may be perfectly good. The manual
click is the friction that keeps that deliberate.

So this automates the analysis and leaves the click: it works out exactly which releases
are superseded and prints them with a link to the page that can action them.

| Field | Type / default | Meaning |
|---|---|---|
| `pypi` | boolean / `false` | Report superseded PyPI releases after a publish. |
| `testpypi` | boolean / `false` | Report superseded TestPyPI releases. |
| `keep` | integer / `0` | How many releases below the newest to leave out of the report, so a rollback target is never suggested. |
| `governance_paths` | string list / the founding documents | fnmatch globs (default `docs/constitution.md`, `docs/commandments.md`, `docs/bill-of-rights.md`, `docs/sd-*.md`). Article V.4 of the Constitution: when a release's range touches any of them — a RATIFIED governance change — every previous release on both indexes is reported superseded, with `keep` and the two switches above overridden. Zero exceptions: the config is machinery and the rule is law. Pass the ratifying push's range as `--governance-since` (see below). |

Two invariants hold regardless of configuration:

- **the version just published is never listed**, excluded by identity rather than by
  version ordering;
- **a version this cannot parse is never listed.** Ordering covers `N.N.N` and
  `N.N.N.devN`, which is what this tooling publishes. Epochs, local segments, post- and
  pre-releases are left out, because half a PEP 440 parser mis-orders them silently and
  here that means naming a good release as a candidate for yanking.

Run it from a release workflow after the upload step. No credentials are involved — the
index JSON it reads is public:

```bash
vibey-gh report-superseded --index pypi --project my-package --version "$VERSION" \
  --governance-since "$GITHUB_EVENT_BEFORE"   # optional: evaluate Article V.4 on the push range
```

`--governance-since` takes the git ref that opened the release range (a push event's
`before` SHA). If the range touches a `governance_paths` file, the report is the
Article V.4 demand: every previous release named, retention window and switches
overridden. An unreadable ref is reported loudly — the rule is never silently waived —
but never fails the release.

It always exits 0: the package is already published by the time it runs, so a bookkeeping
failure is reported rather than turning a successful release red.

## Machine-level: `~/.config/vibey-gh/failover.toml`

The operator-seat failover engine (`vibey-gh failover`, #208) is configured per
**machine**, never per repository — seats describe the operator's laptop, so nothing
about them belongs in a repository's `.vibey-gh.toml`. A missing file is a disabled
engine; nothing here ever self-activates.

```toml
enabled = true
paid_probe = "claude -p ok --max-turns 1"   # exit 0 = the paid lane is alive
interval_seconds = 300

[[seats]]                                    # tried in order; first healthy one wins
name = "gptossloop"
launch = "gptossloop run"
health = "curl -sf http://127.0.0.1:11434/api/tags"

[[seats]]
name = "ollama"
launch = "ollama run qwen2.5-coder"          # empty health = engage without preflight
```

| Field | Type / default | Meaning |
|---|---|---|
| `enabled` | boolean / `false` | The operator writes `true` deliberately; the first live handoff should be supervised. |
| `paid_probe` | string / empty | A shell command whose exit status answers "is the paid lane alive?" — the 296 ms *Credit balance is too low* refusal is exactly what it distinguishes from health. A hang counts as down. |
| `interval_seconds` | integer / `300` | Loop cadence when run without `--once`. |
| `seats` | array of tables / gptossloop | Each seat is a name, a `launch` command, and an optional `health` preflight, judged by exit status — any agent fits without a code change. qwenloop, gptossloop's opt-in Qwen twin (vibey ADR-0064), is a seat you name here. |

Seat state (which agent holds the seat, and its pid) lives in
`~/.local/state/vibey-gh/failover.json`; `--config` and `--state` override both paths.
The handoff is lossless because the seats share one working tree and the
`local-authority` loop keeps local and remote synced throughout.

## `[github_release]`

| Field | Type / default | Meaning |
|---|---|---|
| `enabled` | boolean / `true` | Enable immutable tags and GitHub Releases. |
| `tag_prefix` | string / `v` | Nonempty, whitespace-free tag prefix. |
| `generate_notes` | boolean / `true` | Ask GitHub to generate release notes. |
| `require_new_version` | boolean / `false` | Fail instead of silently doing nothing when a release-branch push does not carry a new version (the tag it would need already exists at a different commit). Leave off for a repository where a docs-only or tooling-only promotion is a normal, frequent, versionless push. |

## `[announce]`

The changelog `vibey-gh announce` posts to Discord after each documentation deploy (see
[operations](operations.md#discord_webhook_url-optional)). Every key is optional.

| Field | Type / default | Meaning |
|---|---|---|
| `enabled` | boolean / `true` | Post at all. Off, the step says so and passes. |
| `webhook_secret` | string / `DISCORD_WEBHOOK_URL` | The repository secret holding the webhook. A secret NAME, rendered into `${{ secrets.… }}`; never the URL. `GITHUB_*` is refused: GitHub reserves the prefix. |
| `username` | string / `vibey` | The name the message is posted under (1–80 characters). Refused where Discord would refuse it: containing `discord`, `clyde`, `@`, `#`, `:` or ` ``` `, or being `everyone` or `here`. |
| `max_changes` | integer / `8` | Lines listed before `…and N more` (1–50). Breaking changes are never counted against it. |
| `max_subject_chars` | integer / `100` | A longer description is cut with `…` (20–400). |
| `max_message_chars` | integer / `2000` | The message's ceiling in UTF-16 units (200–2000, Discord's limit). The message fits by construction: listed lines go first, then breaking lines shorten, then overflowing breaking changes are counted by name. |
| `include_other` | boolean / `true` | List types in no named group under `other_group`; off, they are only counted. |
| `breaking_group` | string / `Breaking` | The heading for any `!` or `BREAKING CHANGE` commit. It always leads. |
| `other_group` | string / `Other` | The heading for types no group names. |
| `groups` | table / `Added = ["feat"]`, `Fixed = ["fix"]` | `[announce.groups]`: label = commit types, in display order. A type may be in one group only. |
| `type_words` | table / `feat = "Feature"`, `fix = "Fix"`, `docs = "Docs"`, `perf = "Performance"`, … | `[announce.type_words]`: the word a type prefix becomes. Keys given here override; the rest keep their defaults. |
| `noise_patterns` | list of regex / merge commits, `chore(merge)`, `chore(release)`, `chore(heartbeat)`, merge-conflict chores | Subjects hidden from the list and counted as `+N maintenance commits`. A breaking change is never noise. |
| `link_pull_requests` | boolean / `true` | Link each line's `#N` (or short commit) to the forge. |
| `link_compare` | boolean / `true` | Link the compare view, or the changelog, after the list. |
| `link_surfaces` | boolean / `true` | End with the channel site and the surfaces this deploy produced. |
| `suppress_embeds` | boolean / `true` | Post with Discord's no-link-preview flag. |
| `changelog_path` | string / `CHANGELOG.md` | A release announces this file's section for its version. Repository-relative; letters, digits and `. _ / -` only, since it is also written into a link. |
| `max_history_pages` | integer / `10` | Pages of 100 runs, and of 100 compared commits, read for the previous position and the range (1–10: the Actions API serves a status-filtered run listing only to its 1000th result). Commits beyond are counted; no accepted announcement inside the window re-anchors, and says so. |
| `max_history_candidates` | integer / `20` | Runs for the branch whose announcement was not accepted that are read, one jobs call each, before the announcement re-anchors and says so (1–100). Staying unknown instead would never recover from a long outage. |

```toml
[announce]
max_changes = 6
include_other = false

[announce.groups]
Added = ["feat"]
Fixed = ["fix", "perf"]
```

## `[rulesets]`

Reconciles GitHub repository rulesets for the integration and release branches, so the
protection `repository-profile.yml` has always only *verified* is actually *set*. Branch
names are not configured here — `[rulesets.integration]` always targets
`branches.integration` and `[rulesets.release]` always targets `branches.release`.

| Field | Type / default | Meaning |
|---|---|---|
| `enabled` | boolean / `true` | Reconcile both rulesets at all. `false` leaves the repository untouched, exactly as before this feature existed. |

### `[rulesets.integration]` and `[rulesets.release]`

| Field | Type / default | Meaning |
|---|---|---|
| `required_checks` | string list / integration: `["Provenance", "Analyze Python", "Documentation contract", "PR evaluate / gate", "PR review / gate"]`; release: the same without the gates | Required status-check contexts — **check-run names, not workflow names** (see below). Empty omits the check requirement entirely. The integration list, less `[pr_automation] ignored_checks` and the gates it routes around, is also what `automation-bootstrap.yml` waits on (see below); empty there means the bootstrap refuses every merge. |
| `strict_required_checks` | boolean / `true` | Require the branch to be up to date with its base before merging. |
| `required_approvals` | integer / integration: `0`, release: `1` (0–6) | Required approving reviews. Integration defaults to `0` because PR automation gates it instead. |
| `dismiss_stale_reviews` | boolean / `true` | Dismiss stale reviews when new commits are pushed. |
| `require_code_owner_review` | boolean / `false` | Require an approving review from the owner `.github/CODEOWNERS` names on a pull request that touches an owned path. Inert without a CODEOWNERS file. Off by default because, with one, it blocks every such pull request until that owner approves. The merge train's `--admin` fallback bypasses this review, so pair it with `[merge_train] protected_paths` for any path that must never merge unattended. |
| `require_conversation_resolution` | boolean / `true` | Require every review thread to be resolved before merging. |
| `require_linear_history` | boolean / `true` | Forbid merge commits onto the branch. |
| `require_signed_commits` | boolean / `false` | Require every commit to be signed. |
| `allow_force_pushes` | boolean / `false` | **Rejected at load time if `true`.** A permanent branch can never be configured to allow force pushes. |
| `allow_deletions` | boolean / `false` | **Rejected at load time if `true`.** A permanent branch can never be configured to allow deletion. |
| `bypass_actors` | string list / `["RepositoryRole:5"]` | `"<ActorType>:<id>"` entries granted to bypass the ruleset. The default is the repository admin role. `[]` means nobody — including the owner. |
| `allowed_merge_methods` | string list / `[]` | The merge methods a pull request into this branch may use: any of `merge`, `squash`, `rebase`. Empty sends no restriction, so the forge's default (every method the repository allows) stands and an upgrade never narrows anybody's merges. A release branch promoted by rebase declares `["rebase"]`: the one hand-run squash of a promotion concatenated every commit message into one body, a quoted skip-ci marker among them, and no push workflow ran on the release branch. A declared merge queue's `merge_method` must be among them. |
| `minimum_coverage` | number 0–100 / absent | GitHub's `code_coverage` rule: the line-coverage percentage a pull request's uploaded coverage must reach before it can merge. **Absent sends no rule**, so an upgrade never starts blocking pull requests on coverage data nobody uploads. Declaring it (or `max_coverage_drop`) renders `{"type": "code_coverage", "parameters": {"minimum_coverage": …, "max_coverage_drop": …}}`, the unset one as `null`. A non-number (a string, or `true`) is a `TypeError` at load; a value outside 0–100, NaN or infinity is a `ValueError`. |
| `absent_rules` | string list / `[]` | Rule types that must **not** exist on this branch's ruleset, e.g. `["code_coverage"]`. Reconciliation otherwise carries forward every live rule the declaration does not name, so a rule added by hand could never be removed from the repository; a type listed here is left out of the payload (the PUT removes it) and reported as `removed rule(s)`, and `vibey-gh rulesets --check` fails (`rule … is live but declared absent`) while it is live. A type this table also declares (for example `code_coverage` with `minimum_coverage`) is a `ValueError` at load; a non-list is a `TypeError`, as is a non-string entry; entries must be unique and non-empty. |
| `max_coverage_drop` | number 0–100 / absent | The most line coverage may fall, in percentage points, against the default branch. Absent is sent as `null` when `minimum_coverage` declares the rule; a live drop nobody declared is reported as drift. Validated like `minimum_coverage`. |

`vibey-gh rulesets --check` (and `ruleset-drift.yml`, daily and on every change to
`.vibey-gh.toml`) compares every live repository ruleset with what these two tables render,
read-only, and fails on drift — including a ruleset nobody declared, named with its bypass
actors. It needs a token with repository-admin authority (`AUTOMERGE_TOKEN`), because the
forge withholds bypass actors from any other; without one the workflow warns that nothing was
checked.

### `[rulesets.integration.merge_queue]` and `[rulesets.release.merge_queue]`

A green pull request is not a green merge: its checks ran against the base as it stood then,
and nothing between that base and the branch tip was ever built with it.
`strict_required_checks` already refuses to merge a stale branch, so without a queue that
proof is bought by hand, one rebase at a time, with the base moving underneath. The queue
builds each member against the real tip in sequence instead (ADR-0036).

All seven of GitHub's `merge_queue` parameters are keys rather than constants, because the
API requires all seven and a value hard-coded here would be a decision taken away from the
next adopter, silently (ADR-0018). The defaults are the shape this repository runs, not a
claim about anyone else's branch flow.

| Field | Type / default | Meaning |
|---|---|---|
| `enabled` | boolean / `false` | Declare the queue at all. **Off by default on purpose:** a merge queue changes when and how every merge happens for everyone using the repository, and switching that on by upgrading a tool would be a behaviour change nobody asked for. |
| `merge_method` | `MERGE` \| `SQUASH` \| `REBASE` / `SQUASH` for integration, `REBASE` for release | How the queue lands a member. Match the branch's own flow — feature pull requests squash into the integration branch, and promotion rebases into the release branch (ADR-0028). |
| `grouping_strategy` | `ALLGREEN` \| `HEADGREEN` / `ALLGREEN` | `ALLGREEN` requires every member of a group to be green; `HEADGREEN` merges on the group head alone, which can land a member that was never green on its own. |
| `check_response_timeout_minutes` | integer 1–360 / `60` | How long the queue waits for a member's checks before treating it as failed. |
| `max_entries_to_build` | integer 1–100 / `5` | How many members are built speculatively at once. |
| `max_entries_to_merge` | integer 1–100 / `5` | How many members may land in one group. |
| `min_entries_to_merge` | integer 1–100 / `1` | How few members a group may contain before the wait below applies. |
| `min_entries_to_merge_wait_minutes` | integer 0–360 / `5` | How long the queue waits for a group to reach `min_entries_to_merge` before merging a smaller one. `0` never waits. |

Out-of-range values and unknown method or strategy names are rejected **at load time**, with
the field named — not at reconcile time, where a typo would surface as an API rejection
halfway through a run.

Declaring the table is not the same as applying it: `vibey-gh rulesets` (or the workflow that
calls it) is what reconciles the queue onto the branch. Declaring it **off** is worth doing
explicitly — a release branch that promotes with one controlled rebase gains nothing from a
queue and would add its wait to every release, and writing that down means the next reader
sees a decision rather than an oversight.

### `required_checks` names check runs, not workflows

This is the one field here that can lock a branch with no way out, so it is worth stating
plainly. A required status check matches a **check run**, and for GitHub Actions a check
run is named for its **job**, not its workflow. The `CI` workflow in this repository
reports as `Lint`, `Build`, and `Test (3.12)`; nothing ever reports as `CI`.

Requiring a name nothing produces does not fail — it *waits*. The branch reports
`N of M required status checks are expected` forever, and because a ruleset has no
"include administrators" toggle the way classic branch protection did, an empty
`bypass_actors` means no one can merge past it. The only exit is editing the ruleset.

Two habits avoid it: name the job, and keep a bypass actor. `[pr_automation].scan_workflows`
names *workflows* and looks like a tempting list to reuse here — it is not one. To find the
real names, open a recent pull request's checks tab, or:

```bash
gh api "repos/OWNER/REPO/commits/$(git rev-parse HEAD)/check-runs" \
  --jq '.check_runs[].name' | sort -u
```

### The integration list also gates the automation bootstrap

`automation-bootstrap.yml` — the admin-only path that merges a repair to privileged workflow
code past PR automation — waits on these names too, so it never names a check this
repository does not produce. `vibey-gh install` renders `[rulesets.integration]
required_checks` into the deployed workflow, less `[pr_automation] ignored_checks` and the
gates the bootstrap exists to route around (`gate`, `PR evaluate / gate`,
`PR review / gate`,
`Automation bootstrap / gate`). With the defaults that is `Provenance`, `Analyze Python`,
and `Documentation contract`; a repository whose CI reports one job named `gates` and
requires only that waits on `gates` alone. Change the list, then re-run `vibey-gh install`
and commit the re-rendered workflow — `vibey-gh check --ci` reports the drift until you do.

The step fails closed: an empty list, a head with no check runs, a named gate that is
absent, or any other check run that is not green each refuse the merge, and the error names
the absent gates. A name that opens a `${{ }}` expression is refused at render time,
because the list is rendered into the step's environment. See
[Workflows](workflows.md#automation-bootstrap) for the whole gate.

Reconciliation is idempotent read-compare-write, the same shape `repository-profile.yml`
already uses for settings and topics: an existing rule type the configuration does not
mention is never removed, only reported. A ruleset the API refuses fails the job with the
API's own reason rather than being silently skipped — a skipped reconciliation would look
identical to a satisfied one. Run `vibey-gh rulesets --dry-run` to inspect the diff before
a workflow run applies it.

### `[rulesets.forgejo]`

Forgejo cannot express every GitHub ruleset rule. A rule named in neither key below stays
refused.

| Field | Type / default | Meaning |
|---|---|---|
| `map` | list / `[]` | Rules to translate to the nearest Forgejo setting: `require_last_push_approval`, `require_code_owner_review`. |
| `waive` | table of rule = reason / empty | Rules to go without, each with a written reason of at least 10 characters: `required_linear_history`, `merge_queue`, `required_review_thread_resolution`, `require_code_owner_review`, `require_last_push_approval`, `bypass_actors`. A rule cannot be both mapped and waived, and every waiver is printed on stderr before the write. |

```toml
[rulesets.forgejo]
map = ["require_last_push_approval"]

[rulesets.forgejo.waive]
merge_queue = "vibey-gh merge-train is this repository's merge queue"
```

## `[sabbath]`

The Sabbath window (sub-doctrine 8.i), sundown Friday to sundown Saturday where the host
stands. The merge train, the promotion and the heartbeat stand down during it, and
[`vibey-gh sabbath`](cli.md) reads and manages it. No coordinates belong in a committed file.

| Field | Type / default | Meaning |
|---|---|---|
| `enabled` | boolean / `true` | Turning the window off is a declared act, never a missing key. |
| `timezone` | string / `""` | The IANA zone the civil day is read in; empty reads the host's own. |
| `local_config` | path / `~/.config/vibey/sabbath.toml` | A host's own file holding `latitude` and `longitude`. `VIBEY_SABBATH_LATITUDE` and `VIBEY_SABBATH_LONGITUDE` work too. |
| `latitude`, `longitude` | numbers / unset | An override for a local, never-committed file; set both or neither. |
| `offset_minutes` | 0–240 / `0` | Widens every window at both edges. |
| `coarse_margin_minutes` | 0–240 / `90` | Extra widening when the location is only a time zone's reference city. |
| `fallback_opens`, `fallback_closes` | `HH:MM` / `14:00`, `23:00` | The window used, in the host's zone, when the host's location cannot be resolved. |
| `location_service` | boolean / `true` | Ask CoreLocation (macOS) or GeoClue (Linux) when their helpers are installed. |
| `resume_dispatch` | boolean / `true` | At the first beat after the window closes, re-fire the held merge train and promotion. |
| `lanes_dir` | path / `~/.local/state/vibey/sabbath-lanes` | Where paused lanes register the command that resumes them. |

## `[autonomy]`

The operator's standing grant to agents. `vibey-gh` does not act on it: agents read it as the
operator's instruction, and it is validated here.

| Field | Type / default | Meaning |
|---|---|---|
| `standing_grant` | boolean / `false` | Whether the grant is in force. |
| `operator_role` | string / `""` | The operator's role, in words. |
| `scope` | list of unique strings / `[]` | What the grant covers. |
| `never` | list of unique strings / `[]` | The grant's bounds. It must not be empty while `standing_grant` is true. |

## `[gates]`

The graduated gate ladder, read by the git hooks, CI and [`vibey-gh gates`](cli.md). Each level
holds every check of the levels below it.

| Field | Type / default | Meaning |
|---|---|---|
| `levels` | list / required | Level names, smallest to largest, none twice. |
| `test_shards`, `compatibility_shards` | integer at least 1 / `1` | How many runners the suite, and each compatibility interpreter's run, is split across. |

`[gates.adds]` maps each level to the checks it adds; every level adds at least one, and every
declared check is added by exactly one level. `[gates.triggers]` maps each trigger to a level and
must name `pre-commit`, `pre-push`, `pull-request-feature`, `pull-request-integration`,
`pull-request-release`, `push`, `schedule`, `workflow_dispatch` and `merge_group`; a later
trigger in the pipeline never runs less than an earlier one. An unknown event, or a pull request
with an unknown base, earns the top level. `[gates.check.<id>]` describes one check:

| Key | Meaning |
|---|---|
| `local` | The commands a hook runs, in order, each as a list of arguments. |
| `ci` | Where CI runs it, as `<workflow>:<job>[:<step>]`. |
| `precommit` | The pre-commit framework hook id that runs it. |
| `hook` | A git hook file that runs it. |
| `after` | A check, held at the same level or below, that must finish first. |
| `stands_for` | Lower-level checks this one runs inside it. |
| `when`, `unless` | Path globs over the changed files that decide whether the check has anything to judge. |
| `stream` | Show the check's output live. |

## `[measure]`

| Field | Type / default | Meaning |
|---|---|---|
| `log` | path / `.vibey/measurements.jsonl` | The log `vibey-gh` appends one measurement per command to. `VIBEY_MEASURE_LOG` overrides it. |

## `[workflow_names]`

Every workflow name the rendered templates depend on. Templates chain by `workflow_run`, which
matches a workflow's display **name**, so these are keys rather than constants: a hardcoded name
silently assumes every adopter calls its pipeline `CI` and its publish step `Release`. When that
assumption is wrong the trigger simply never matches and nothing runs, with no error anywhere —
the silence is the whole danger.

**Two kinds live in this table.**

- `ci` and `release` name workflows the **adopter owns**. vibey-gh renders neither, and never
  installs or renames those files; it only needs to know what they are called in order to trigger
  off them. These genuinely differ per repository.
- The rest name **vibey-gh's own templates**. Renaming one is safe: each template renders its own
  `name:` from the same field the other templates trigger on, so both sides move together and the
  chain cannot drift.

| Field | Default |
|---|---|
| `ci` | `CI` |
| `release` | `Release` |
| `provenance` | `Provenance` |
| `pr_evaluate` | `PR evaluate` |
| `pr_review` | `PR review` |
| `merge_train` | `Merge train` |
| `promote` | `Promote` |
| `release_surfaces` | `Release surfaces` |
| `release_repair` | `Release repair` |
| `github_release` | `GitHub Release` |
| `repository_profile` | `Repository profile` |
| `skip_markers` | `Skip markers` |
| `changelog` | `Changelog` |
| `branch_health` | `Branch health` |
| `ruleset_drift` | `Ruleset drift` |

Note the distinction from `required_checks` (see `[rulesets]`): these are **workflow**
names. A required status check matches a **check-run** name, which for GitHub Actions is the
job's name, not the workflow's.

## `[repository_profile]`

| Field | Type / default | Meaning |
|---|---|---|
| `enabled` | boolean / `true` | Reconcile repository settings. |
| `description` | string / derived | Description, at most 350 characters. |
| `topics` | string list / five automation topics | Lowercase topics, maximum 20. |
| `has_issues`, `has_projects`, `has_discussions` | boolean / `true` | Enable collaboration features. |
| `has_wiki` | boolean / `false` | Enable the wiki. |
| `allow_squash_merge`, `allow_rebase_merge`, `allow_auto_merge` | boolean / `true` | Allowed merge mechanisms. |
| `allow_merge_commit` | boolean / `false` | Permit merge commits. |
| `delete_branch_on_merge` | boolean / `false` | GitHub's own blanket auto-delete-on-merge. Keep false because `develop` heads promotion PRs and would itself be deleted. This is independent of branch cleanup: the merge train and Automation bootstrap already delete a merged PR's head branch themselves, through a guarded API call, whenever it is not a permanent, integration, or release branch and not a fork — regardless of this setting. |
| `web_commit_signoff_required` | boolean / `true` | Require web-editor signoff. |
| `vulnerability_alerts`, `automated_security_fixes` | boolean / `true` | Enable dependency security services. |
| `squash_merge_commit_title`, `squash_merge_commit_message` | string / `""` (not managed) | What a squash merge proposes as its commit, in the API's own words: title `PR_TITLE` or `COMMIT_OR_PR_TITLE`, message `PR_BODY`, `COMMIT_MESSAGES` or `BLANK`. Declared together or not at all, and `COMMIT_OR_PR_TITLE` only with `COMMIT_MESSAGES` (the forge's pairing rule). Empty sends nothing and verifies nothing. The forge's own default concatenates every commit message into the body, which is how a quoted skip-ci marker from a branch's history reached a release commit; `PR_TITLE` with `PR_BODY` proposes only what the author wrote, and `skip-markers.yml` checks both. |
| `fail_check` | boolean / `false` | Does a live repository setting that differs from this table fail `vibey-gh check --ci`? Advisory by default, so an adopter upgrading into the audit does not go red for drift that was already there. The audit is read-only and covers the flags above, the squash-commit title and message when declared, the description (the workflow's fallback sentence when empty) and the topic set (order ignored). A setting the forge withheld from the token, or a read that could not be made (no `gh`, no token, another forge), is `settings drift: not surveyed — …` and never counted as matching. Under `--quiet` it runs only when this is `true`. |

## `[skip_markers]`

GitHub runs no `push` or `pull_request` workflow for a commit whose message carries a skip
marker — the bracketed skip-ci spellings in `config.SKIP_MARKERS`, or a skip-checks trailer.
On a permanent branch that is CI, the publish, the tag and the documentation all skipped with
nothing red anywhere. `vibey-gh skip-marker-check`, run by `skip-markers.yml` (check name
`No skip markers`) on every pull request into the integration or release branch and on every
merge-queue group, refuses one in any commit of the range and in the title and body a squash
commits. List the check in `required_checks` and the workflow in `scan_workflows` for it to
gate.

| Field | Type / default | Meaning |
|---|---|---|
| `enabled` | boolean / `true` | Run the check. `false` renders a job that never runs. |
| `exempt_authors` | string list / `[]` | Commit authors — an exact name or e-mail — whose own commit messages may carry a marker, for an automation that deliberately skips CI on its bookkeeping. Never covers a title or body, and never a pull request into the release branch, whose push is the publish. |

GitHub does not start a `pull_request` run at all when the pull request's HEAD commit carries
the marker, so in that one case the check never reports; as a required check, that blocks the
merge until the commit is reworded.

## `[advisories]`

The dependency-advisory gate. `vibey-gh advisory-check` runs `npm audit --json` in each workspace
it is given and fails on every advisory at `audit_level` or worse, exactly as
`npm audit --audit-level=<level>` does, unless `exceptions_file` declares an exception for it.
CI runs it in place of `npm audit`. Without the table, the gate is `npm audit --audit-level=high`
with no exceptions.

| Field | Type / default | Meaning |
|---|---|---|
| `audit_level` | string / `"high"` | The lowest severity that fails: `low`, `moderate`, `high` or `critical`. |
| `exceptions_file` | path / `".github/advisory-exceptions.toml"` | The repository-relative file of declared exceptions. Absent, nothing is excepted. Make it a protected path (`[merge_train] protected_paths` and CODEOWNERS), so accepting a risk takes a code owner and a human merge. |
| `max_exception_days` | integer / `30` | The longest an exception may be declared for: `expires` at most this many days after `added`. |
| `warn_days` | integer / `7` | How many days before an exception expires every run warns. At most `max_exception_days`. |
| `on_unavailable` | `"fail"` or `"warn"` / `"fail"` | What happens when the advisory service itself is unreachable (a network timeout or a 5xx), so no audit ran. `fail` keeps the gate closed; `warn` prints a `::warning::` naming the workspace and reason and does not block. It never applies to an audit that did run: a malformed report, a missing lockfile or a real advisory still fails. |

Each exception is one `[[exception]]` table in `exceptions_file`. Every key is required except
`upstream` and `fix_unreachable`:

| Key | Meaning |
|---|---|
| `advisory` | The GitHub advisory id, `GHSA-xxxx-xxxx-xxxx`. An advisory npm reports without one cannot be excepted. |
| `package` | The vulnerable package the advisory names. |
| `workspace` | The repository-relative directory whose `package-lock.json` is audited. |
| `reason` | Why the vulnerable code is not reached, with the evidence. |
| `added`, `expires` | Unquoted TOML dates. The exception is honoured before `expires` and refused from that day on. |
| `retire_when` | The condition that ends it early, such as a patched release. |
| `upstream` | A list of links to where that condition is tracked. |
| `fix_unreachable` | Lets the exception stand although a patched release exists, because no package that depends on this one accepts it: who pins the vulnerable range, what that range is, and what was tried. The check verifies one thing itself, that the package is **dev-only** in the workspace's `package-lock.json` (present, and every copy marked `dev`), and refuses the key for a package that ships. It cannot verify that no dependent accepts the fix, so a reviewer must, and `max_exception_days` makes someone look again. |

The check also fails when an exception matches nothing at `audit_level` or worse, when its
package has a patched release in the GitHub advisory database (unless it declares
`fix_unreachable` and is dev-only), and when it names a workspace with no lockfile. Each workspace is judged only against its own exceptions.

## `[forge_retry]`

Which forge failures a `gh` call is asked again after, and how long it waits first. Only calls
that are safe to repeat use it — today every call `vibey-gh issue-triage` makes, which are reads,
`gh label create --force` and label edits — because a 504 does not say whether the request
landed. A failure is transient when its status is in `transient_statuses`, its text holds one of
`transient_messages`, or it is a secondary rate limit (`rate_limit_messages`) that carries
`Retry-After`. Every other failure, and the last of a run of transient ones, fails exactly as it
did without the table; the last one also says how many attempts it took. Each retry prints one
line on stderr naming the command, the reason and the wait. Without the table, the defaults
below apply.

| Field | Type / default | Meaning |
|---|---|---|
| `retries` | integer / `3` | Further attempts after the first, from 0 to 10. 0 runs each call once. |
| `backoff_seconds` | number / `5` | The wait before the first retry, doubled before each one after it. |
| `max_backoff_seconds` | number / `60` | The longest that doubling ever waits. At least `backoff_seconds`. |
| `max_retry_after_seconds` | number / `300` | The longest `Retry-After` honoured. A rate limit asking for longer is not retried. |
| `transient_statuses` | list of integers / `[502, 503, 504]` | HTTP statuses that mean "not now". Only 5xx codes are accepted. |
| `transient_messages` | list of strings / `["Something went wrong while executing your query"]` | Text that marks a failure transient, matched without regard to case. The default is GitHub GraphQL's internal-error answer. |
| `rate_limit_messages` | list of strings / `["secondary rate limit"]` | Text that marks a rate limit, retried only when the answer carries `Retry-After`, after exactly that long. |

## `[changelog]`

The changelog written as fragments: one new file per change, `<slug>.<type>.md`, in a
fragments directory beside the changelog it belongs to, holding the entry exactly as it should
read there (the bullet included, in the file's own style). Every pull request used to add its
entry under the same unreleased heading, so any two open pull requests touched the same lines
and the second to merge conflicted -- and `merge=union` does not help on GitHub, whose
mergeability never runs a custom driver. A new file cannot conflict.

`vibey-gh changelog assemble` files every fragment under its type's `### ` heading in the
unreleased section -- creating the section, above the newest version's, or the heading, in
`types` order, where absent, and never a second heading of the same name -- and deletes it, so
a second run changes nothing. Entries already in the section stay where they are; one
without a heading stays first. `vibey-gh promote` runs the release form in the release commit:
the fold, then each `versioned` changelog's unreleased section becomes `## <release_heading>`
with a fresh, empty one above it, so a release needs no hand step. `vibey-gh version --apply`
(a deliberate bump) does the same. A malformed fragment stops the fold before anything is
written.

`vibey-gh changelog check`, run by `changelog.yml` (check name `Changelog fragment`) on every
pull request into the integration branch, refuses a pull request that changes a `require_for`
path without adding a well-formed fragment, unless it carries `skip_label`; one that adds or
changes a malformed fragment, whatever its labels; and one that edits an unreleased section by
hand -- the conflict this exists to end. A release cut, which empties the section into a new
version's, is not an edit. List the workflow in `scan_workflows` for it to gate.

| Field | Type / default | Meaning |
|---|---|---|
| `enabled` | boolean / `false` | Check pull requests, and fold fragments in at release. Off by default, so a repository's pull requests and releases are unchanged until it declares the table; `false` renders a job that never runs. |
| `require_for` | string list / `[]` | Shell-style globs (`fnmatch`, `*` crossing `/`) over repository-root paths: a pull request changing a path one matches must add a fragment. Fragments and the changelogs themselves never count. Empty requires none, and the check still refuses malformed fragments and hand edits. |
| `skip_label` | string / `no-changelog` | The pull-request label that waives the fragment requirement, for a change no reader of the changelog would miss. It never waives a malformed fragment or a hand edit. Empty means nothing is waived. `changelog.yml` creates it, or brings it up to date, on every pull request from this repository (`vibey-gh changelog ensure-label`, idempotent), so it never has to be made by hand. |
| `types` | table / see below | Each type a fragment name may carry, mapped to the `### ` heading its entries are filed under. Declaration order is heading order. Keys are lowercase words joined by hyphens; headings are unique, compared without case. Declaring the table replaces the default whole. |
| `release_heading` | string / `[{version}] ({date})` | The heading a versioned changelog's unreleased section becomes at release, after `## `. Must carry `{version}`; `{date}` is the release day, `YYYY-MM-DD`, in UTC. A version that already has its heading, on any date, is not cut again. |
| `files` | array of tables / one, `CHANGELOG.md` | The changelogs, each `{changelog, fragments, unreleased, versioned}`, below. |

The default `types`, in order: `breaking` = `BREAKING CHANGES`, `feature` = `Features`, `fix` =
`Bug Fixes`, `perf` = `Performance Improvements`, `refactor` = `Code Refactoring`, `removed` =
`Removed`, `docs` = `Documentation`, `chore` = `Miscellaneous Chores`.

Each `[[changelog.files]]` entry:

| Field | Type / default | Meaning |
|---|---|---|
| `changelog` | string / required | The changelog, repository-relative. Created as `# Changelog` when a fragment is first folded into one that does not exist. |
| `fragments` | string / `changelog.d` beside `changelog` | The directory its fragments wait in. Fragments are files directly in it; a dotfile is ignored, anything else is a malformed fragment. Emptied by `assemble`, it is removed. |
| `unreleased` | string / `[Unreleased]` | The heading text, after `## `, of the section fragments are folded into. Matched without regard to case. |
| `versioned` | boolean / `true` | Whether a release cuts the section into the version's own. `false` for a changelog whose unreleased section is all it keeps. |

A fragment's slug is letters, digits, `-` and `_` (the pull request's number or a short
name); its content may not carry a heading. Two fragments of one type are filed in name order.

```toml
[changelog]
enabled = true
require_for = ["src/*", "pyproject.toml"]

[[changelog.files]]
changelog = "CHANGELOG.md"
```

## `[branch_health]`

After every CI run on a push to the integration or release branch, `branch-health.yml` runs
`vibey-gh branch-health`, which keeps ONE tracking issue per branch: opened or updated while a
watched job failed, closed with a note when the tip is green again. A cancelled run, or a run
whose commit is no longer the tip, changes nothing.

| Field | Type / default | Meaning |
|---|---|---|
| `enabled` | boolean / `true` | Run the alert. |
| `checks` | string list / `[]` | The job names that decide red and green for both branches. Empty uses each branch's own `[rulesets.*] required_checks`. |
| `labels` | string list / `[]` | Labels applied when the issue is opened. They must already exist. |
| `reproduce` | table / `{}` | `"<check>"` or `"<check> :: <step>"` = the command that reproduces that failure locally. `{test}` is replaced by the first failing test id the job log names, shell-quoted; a command that needs it gets no command when the log gave none. The most specific key wins. A check with no entry is reported as having no declared command, never guessed. |
| `test_id_pattern` | regex / `^FAILED (\S+)` | Matched against each log line, GitHub's timestamp prefix removed; group 1 (else the whole match) is the test id. The default is pytest's short summary. |
| `log_bytes` | integer / `4194304` | The most of a failed job's log that is read. Past it the tail is kept, line numbers are dropped and the issue says so. |

For each failed watched job the issue and its per-run comment carry the failed step (linked), the first failing test id with its job-log line, and the mapped command. A log that cannot be fetched (`actions: read` is needed) never stops the issue being filed; the field says it is unknown.

## `[pin_actions]`

`vibey-gh pin-actions --refresh` is the only thing that moves the commit pins of a repository's
hand-written workflows: a pin never moves by itself, and Dependabot ignores a dependency, not a
file. `pin-freshness.yml` runs `pin-actions --check-stale --tracking-issue` weekly.

| Field | Type / default | Meaning |
|---|---|---|
| `hold` | string list / `[]` | `owner/repo` actions a refresh leaves on the commit they are on. A held pin is reported, never counted stale. |
| `labels` | string list / `[]` | Labels applied when the stale-pin issue is opened. They must already exist. |

## `[documentation]`

| Field | Type / default | Meaning |
|---|---|---|
| `enabled`, `ai_maintenance` | boolean / `true` | Require and AI-maintain the documentation suite. |
| `model` | string / `claude-sonnet-5` | Documentation model. |
| `required_files` | string list / built-in FOSS and agent suite | Required documentation paths. |
| `production_label`, `preview_label` | strings / `Production`, `Preview` | Human-facing channel names. |
| `production_indexing` | boolean / `true` | Permit production indexing. |
| `preview_indexing` | boolean / `false` | Permit preview indexing. |
| `generate_robots`, `generate_sitemap_index`, `generate_llms_txt`, `generate_llms_full_txt`, `generate_json_ld` | boolean / `true` | Generate robot, search, LLM, and structured metadata. |
| `generate_book`, `generate_paper` | boolean / `false` | Export the built site as a book (`book.epub`, `book-print.html`, and `book.pdf` when the runner has a Chromium) and render `docs/paper.md` as a journal-class PDF (`paper.pdf`), published at the root of each channel site. Everything that was actually produced is then linked from every page's navigation and footer, from the channel chooser, and from `llms.txt`, and — on the release channel, when `[github_release]` is enabled — attached to the GitHub Release for that exact version as permanent assets. Links are rendered from what exists on the deploy, never from these flags, so a page never links a file that was not built. The book's print interior is the standard KDP 6x9in paperback (0.75in top and bottom, 0.5in outside, a 0.5in gutter, 11pt serif); its trim, margins, gutter and type are `vibey-gh book` flags (see the CLI reference), and the managed workflow does not pass them yet, so a published book uses those defaults — the 0.5in gutter meets KDP's minimum for 151–300 pages. |
| `paper_gate` | string / empty | A command `release-surfaces.yml` runs from the repository root before the paper's figures are rendered and the paper is published, when `generate_paper` is on and `docs/paper.md` exists -- the vibey repository's is `python scripts/paper_publishability.py check`, the mechanical half of its `journal-publishability-criteria` skill, which CI's meta-test also runs on every pull request. A gate that fails fails the docs job, so the paper is not published. Empty declares no gate, and the step says so with a notice rather than passing silently. One line; rendered shell-quoted into the step. |
| `math` | boolean / `false` | Render LaTeX on the published site: `$...$` and `$$...$$` math, kept intact through Markdown by `pymdownx.arithmatex` (installed at build time), and ```` ```latex ```` theorem-like environments (`invariant`, `theorem`, `lemma`, `definition`, `proposition`, `corollary`, `proof`, `verbatim`), converted to styled blocks. Typeset by MathJax 3.2.2, fetched from the npm registry at build time, verified against a pinned checksum and served from the site itself, so a reader's browser contacts no CDN. Off by default because every `$...$` pair in prose becomes math. |
| `governance_source` | string / empty | Repository-relative directory holding the governance corpus (`constitution.md`, `doctrines.md`, `commandments.md`, `bill-of-rights.md`, `sd-*.md`). When set, every channel site publishes those documents as a **Governance** section — so they are also chapters of the book — copied from this single source at build time, and every page's navigation and footer, the channel chooser and `llms.txt` link the pages that were published (sub-doctrine 7.b, governance in plain sight). Empty publishes nothing. |
| `corpus_index` | string / `corpus-index.json` | Repository-relative path of the index `vibey-gh corpus-index` writes; shipped beside each channel site after the build so the published law can be integrity-checked offline. |
| `funding_bitcoin`, `funding_monero`, `funding_ethereum` | string / empty | Opt-in funding signage (#198): when set, a small footer line beside the provenance signage offers the address as text with a copy button — never a payment-processor link. Each address is shape-validated at config load (bech32/Base58 for Bitcoin, 95/106-char Monero base58, `0x`+40-hex for Ethereum); a malformed value is a configuration error, and no default ever ships. The render is verbatim from this file, so any change to an address is a reviewed, fingerprinted commit. |
| `funding_label` | string / `Support this work` | The sentence introducing the funding line. |
| `bottom_nav` | boolean / `true` | Clone the theme's own `rel="prev"`/`rel="next"` header anchors into a previous/next bar at the bottom of every published page, so a reader who has just finished a page — especially on a phone — can move on from where they already are. Pages without those anchors (the channel picker, 404) get no bar. `false` disables the injection. |
| `author_name` | string / `Adam Matthew Steinberger` | Reserved documentation-provenance author label. Parsed and validated (non-empty), but not yet emitted into any generated asset. |
| `author_url` | URL / `https://vibewithadam.matthewsteinberger.com` | The author's own address. Stated in the rendered paper's first-page provenance note and provenance paragraph (`vibey-gh paper --author-url`), beside the revision the paper was rendered from and the time it was rendered. |
| `author_email` | email / empty | The paper's corresponding-author address. When set, it appears in the IEEEtran byline and the provenance paragraph; empty omits it. Must be a plain `mailbox@host` address. |
| `author_affiliation` | string / empty | The affiliation line under the author's name in the paper's byline. Empty omits it. |
| `google_analytics_id` | string / empty (disabled) | GA4 measurement ID (`G-<alphanumeric>`) injected into every page of both generated documentation channels and the channel-picker page. Empty disables Google Analytics entirely: no script tag is emitted and no request ever reaches Google. |
| `cookie_consent` | boolean / `true` | Cookie consent for the analytics snippet. When set and a GA4 measurement ID is configured, every published page and the channel-picker index deny analytics storage by default (Google Consent Mode v2) and show an accept/decline banner whose choice is remembered per browser, so no analytics cookie is set before the reader accepts. `false` renders the plain gtag snippet; with no measurement ID nothing renders either way. |
| `favicon` | string / `📘` | One or two emoji render as a zero-asset SVG favicon (plus a matching `apple-touch-icon`). A value that starts with `http://`, `https://`, or `/`, or whose last path segment contains a `.`, is instead used verbatim as a `<link rel="icon">` URL. Empty omits the favicon link. |
| `og_image` | URL / empty | Social preview image rendered into the Open Graph and Twitter Card meta tags on every generated page. Empty falls back to GitHub's own generated OpenGraph card for the release commit, which always exists and stays current. |
| `twitter_site` | string / empty | `@handle` rendered as the `twitter:site` meta tag. Empty omits the tag. |
| `twitter_creator` | string / empty | `@handle` rendered as the `twitter:creator` meta tag. Empty omits the tag. |
| `keywords` | string list / empty | Rendered as the page's `<meta name="keywords">` and, when `generate_json_ld` is enabled, the JSON-LD `keywords` property. Empty falls back to `[name, owner, "documentation", "release notes", "changelog"]`. Entries must not contain `<`, `>`, `"`, a comma, or a newline. |
| `author` | string / empty | Rendered as the page's `<meta name="author">` and, when `generate_json_ld` is enabled, the JSON-LD `author.name`. Empty falls back to the repository owner. Distinct from `author_name`/`author_url` below, which are not yet emitted anywhere. |
| `theme_color` | hex colour / `#080b14` | Rendered as `<meta name="theme-color">` when non-empty. Must match `^#[0-9a-fA-F]{3,8}$`. |
| `locale` | string / `en_US` | Rendered as `og:locale` and, when `generate_json_ld` is enabled, the JSON-LD `inLanguage` (with `_` replaced by `-`). |
| `google_site_verification` | string / empty | Google Search Console "HTML tag" verification token — the bare `content=` value, not the whole `<meta>` tag; must match `^[A-Za-z0-9_-]{1,128}$`. Rendered as a `<meta name="google-site-verification">` tag on every published page and the channel-picker index, so it survives Pages redeploys, unlike a hand-uploaded verification file. |
| `site_root_files` | string list / empty | Repository-relative files copied by basename into the Pages root on every release-surfaces deploy — the declared answer to Search Console's "HTML file" verification (e.g. `site_root_files = ["googleebf918639d02415d.html"]`), which a hand-uploaded file cannot give because each rebuild wipes the Pages root. Entries must stay inside the repository, carry no whitespace or shell metacharacters, and have unique file names; a declared file missing from the checkout fails the deploy rather than publishing without it. Empty copies nothing. |
| `site_requirements` | string list / empty | Extra packages installed before the published site is built, as PEP 508 requirement specifiers. Each is shell-quoted, so `"mkdocs-material[imaging] >= 9.5"` stays one argument. |
| `site_requirements_file` | path / `docs/requirements.txt` | Installed with `pip install -r` when the file exists. Absent, the step is skipped; empty disables the hook entirely. |
| `properdocs_version` | string / `1.6.7` | The `properdocs` and `properdocs-theme-mkdocs` version the site build pins. |

### Installing what your site actually needs

ProperDocs depends on `properdocs` and its theme, and on nothing your `properdocs.yml`
declares. A site configuring `mkdocs-gen-files`, `mkdocs-literate-nav`, a Material theme,
or any `pymdownx.*` markdown extension needs those packages present, or the `--strict`
build fails on the first one it reaches — the plugin is simply not installed.

Declare them once, either inline or in the conventional requirements file:

```toml
[documentation]
site_requirements = [
  "mkdocs-gen-files",
  "mkdocs-literate-nav",
  "pymdown-extensions>=10.7",
]
```

Both hooks are no-ops when unused, so a repository whose site needs nothing extra is
unaffected. This cannot have a useful default: which packages a site needs follows from
that site's own configuration.

`author_name` and `author_url` exist for a planned author credit in the generated
Pages sites and are exercised by config parsing, validation, and tests today, but
`release-surfaces.yml` never reads either one, so setting these two keys has no
visible effect on a generated site yet. This is unrelated to `author` above: that
field is already wired into the rendered `<meta name="author">` tag and the JSON-LD
`author.name` property.

`favicon`, `og_image`, `twitter_site`, `twitter_creator`, `keywords`, `author`,
`theme_color`, and `locale` land verbatim in rendered HTML and workflow YAML, so
each is validated at load time rather than discovered on a published page: none
of the string-valued fields may contain `<`, `>`, `"`, or a newline, `keywords`
entries additionally reject commas, and `theme_color` must match a hex colour
pattern.

Run `vibey-gh install`, review and commit generated assets, then run
`vibey-gh check --ci`. Identity and Pages URLs are derived at runtime.

## `[marketplace]`

The one Claude Code marketplace at the repository root, for a monorepo whose plugin
marketplaces are workspace members. `/plugin marketplace add owner/repo` reads exactly
`<repo>/.claude-plugin/marketplace.json` and nothing else; `vibey-gh marketplace` renders
that file from the members' own manifests — every plugin, its `./` source re-rooted from
the member to the repository, all other fields verbatim, the owner taken from the first
member — and `vibey-gh check` fails whenever the file on disk is not what the members render
to. The members' manifests are untouched, so a member's own package keeps shipping its
marketplace under its own name. Empty `members` renders nothing and checks nothing.

| Field | Type / default | Meaning |
|---|---|---|
| `name` | string / empty | The root marketplace's own name — what users type after `@` in `/plugin install <plugin>@<name>`. Kebab-case, required when `members` is set. Claude Code registers one marketplace per name per user, so this must differ from every member's own name (this repository's root is `vibey`; the packaged vibey-skills stays `vibey-skills`). |
| `members` | string list / empty | Repository-relative directories each holding a `.claude-plugin/marketplace.json`, in the order their plugins appear in the root. No absolute paths, no `..`, no whitespace or shell metacharacters. |
| `description` | string / empty | The root manifest's human description. Empty derives one from the plugin count and the members. |
| `packaged` | string / empty | A repository-relative `.json` path for a second rendering: the root manifest with every `./` source flattened to `./plugins/<the source folder's last segment>`, for a package that ships every member's plugin trees side by side under one `plugins/` folder. `vibey-gh marketplace` writes it beside the root manifest and `check` reports drift in either. Two plugins whose folders share a last segment are refused. Empty renders and checks nothing. |

Rendering is strict, and every failure names the member: a manifest that is missing,
unreadable, has no `name`, no `owner.name` or no `plugins`; a plugin entry with no `name` or
no `source`; a `./` source that leaves its member (`..`), carries a backslash or resolves to
a directory without `.claude-plugin/plugin.json`; or one plugin name declared by two members.
A source that is not a string (a `github`/`url` object) is remote, not member-relative, and
passes through untouched.

```toml
[marketplace]
name = "vibey"
members = ["plugins"]
packaged = "packaging/marketplace.packaged.json"
```

## Advanced debug environment

| Variable | Default | Meaning |
|---|---|---|
| `VIBEY_GH_DEBUG` | unset | Set to `1`, `true`, `yes`, or `on` to enable structured branch tracing. |
| `VIBEY_GH_DEBUG_LOG` | stderr | Append JSONL trace events to this operator-controlled path. |
| `VIBEY_GH_TRACE_ID` | generated UUID | Correlate the trace with a wider diagnostic session. |

GitHub correlation is read from `GITHUB_RUN_ID`, `GITHUB_RUN_ATTEMPT`, and `GITHUB_SHA`.
These controls affect diagnostics only; source validation always confirms that every
configured Python control-flow opcode can be represented by the tracer.

These environment variables only ever scope the tracer to `vibey_gh`'s own installed
package directory; there is no CLI flag or environment variable to point it at a
consuming project's source tree. A project embedding `vibey.infrastructure.gh.services.branch_tracer` directly can
call `enable(roots=(...))` with its own package directories to trace its own code instead.
