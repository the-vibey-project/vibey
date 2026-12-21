# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Configuration for the GitHub automation, read from `.vibey-gh.toml`.

Every project-specific decision lives here so the logic beside it can stay general:

    [fingerprint]
    text     = "Made with love by Vibey, ..."      # the source-header comment
    trailer  = "Made-With: Made with ❤️ by ..."    # the commit trailer
    sources  = ["tools/*.py", ".github/workflows/*.yml"]

    [version]
    files         = ["src/pkg/__init__.py", "manifest.json"]
    content_paths = ["plugins/"]     # a change here is a MINOR release
    code_paths    = ["src/"]         # a change here alone is a PATCH
    max_major     = 0                # optional ceiling: a break derives a minor, not 1.0.0
    regenerate    = [["python", "scripts/render.py"]]  # argv run after every bump; what
                                     # it rewrites joins the release commit

    [branches]
    integration = "develop"
    release     = "main"

    [install]
    workflows = []            # omit for all of them; [] for hooks and the CLI only
    fallback_package = "vibey-engine"  # the distribution a rendered workflow or hook installs
                              # this tooling from when the repository has no copy of it
    pin_version = false       # pin that rendered `pip install vibey-engine` to the exact
                              # version that rendered it, instead of the latest release
    # pin = "4.6.0"           # with pin_version = true: pin to this exact release instead

    [issue_automation]
    enabled        = true               # propose a solution branch for a published issue
    branch_prefix  = "vibey-gh/issue"   # namespace every proposal branch lives under
    required_label = "vibey-gh:solve"   # what opts an outside author's issue in

    [platform]
    kind = "forgejo"        # the sovereign, self-hosted default forge; github/gitlab declared-only
    host = ""               # that forge's host; empty means the adapter's own default, forgejo.local
    repository = "owner/name"  # optional namespace; otherwise read origin's URL
    token_env = "GITLAB_TOKEN"  # name of the environment variable, never the secret itself

Absent keys fall back to the defaults below, so a repository that agrees with them needs
    no file at all. `tomllib` is stdlib from 3.11, and this package requires Python 3.12+.
"""

from __future__ import annotations

import dataclasses
import math
import os
import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, ClassVar
from urllib.parse import urlsplit

from vibey.infrastructure.gh.forge import ForgeKind

CONFIG_NAME = ".vibey-gh.toml"

# One parsed table of the operator-written configuration file.
type TomlTable = dict[str, Any]  # Any: what tomllib.loads returns; each reader checks its values


def _finite_forecast_number(name: str, value: object) -> float:
    """Return a real finite forecast number, rejecting bool's ``int`` inheritance."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"{name} must be a finite number: {value!r}")  # noqa: TRY004
    if not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number: {value!r}")
    return float(value)


DEFAULT_TEXT = (
    "Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), "
    "Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) "
    "([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/))."
)
# Every text this project has EVER stamped. When `fingerprint.text` changes, `check
# --apply` must REPLACE a header carrying one of these rather than stack the new header
# above it — stacking is exactly what happened the last time the text changed, and it left
# 770 files across five repositories carrying two provenance comments while `check`
# reported ok. The version deriver discounts these the same way it discounts the current
# text, so a migration sweep is not a release.
DEFAULT_SUPERSEDED_TEXTS = (
    # The old text keeps the OLD url on purpose: this list exists to RECOGNISE what was
    # previously stamped, and a sweep that "fixes" this line breaks the recognition.
    #
    # The repositories moved to the `the-vibey-project` organisation, and GitHub Pages
    # follows the repository: `adammatthewsteinberger.github.io/vibey/` now lives only as
    # long as GitHub's transfer redirect does. The product link in the header had to move
    # with it. The author link did not — the person is unchanged by the transfer.
    (
        "Made with ❤️ by [Vibey](https://adammatthewsteinberger.github.io/vibey/), "
        "Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) "
        "([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/))."
    ),
    (
        "Made with ❤️ by [Vibey](https://adammatthewsteinberger.github.io/vibey/), "
        "Developed by [Adam Matthew Steinberger](https://hire.adam.matthewsteinberger.com/) "
        "([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/))."
    ),
    "Made with love by Vibey, the auto-vibecoding machine by Adam Matthew Steinberger.",
)
DEFAULT_TRAILER_KEY = "Made-With"
DEFAULT_TRAILER = f"{DEFAULT_TRAILER_KEY}: {DEFAULT_TEXT}"
DEFAULT_SOURCES = ("tools/*.py", "src/**/*.py", ".github/workflows/*.yml")
# Workflows whose completion makes a pull request worth re-evaluating. Only names a
# repository plausibly has: "API drift (Cloud Agents OpenAPI)" used to be here and is not
# an adopter's workflow at all — it is this project's own five-surface self-test, so every
# adopter had to notice it and take it back out.
# This list is two things at once, and the second is easy to miss: it names the workflows
# whose completion re-triggers evaluation, *and* it is rendered into `pr-evaluate.yml`'s
# `workflow_run` trigger. So a workflow whose check gates a merge but is absent here can
# never announce that it finished — the rollup counts it as pending, the last scan to
# complete triggers the final evaluation, and if this one finishes after that, nothing
# looks again. `Conventional Commits` is in this list for exactly that reason: it is a
# managed template, its `enforce` check gates, and leaving it out deadlocked a pull
# request that had nothing wrong with it.
DEFAULT_SCAN_WORKFLOWS = (
    "CI",
    "Provenance",
    "CodeQL",
    "Docs",
    "Conventional Commits",
)
# Files every branch appends to, so two branches almost always touch the same lines.
# Git's built-in `union` driver keeps both sides instead of reporting a conflict, which is
# exactly right for an append-only log and wrong for anything with structure.
DEFAULT_UNION_MERGE_PATHS = ("CHANGELOG.md",)
DEFAULT_IGNORED_CHECKS = (
    # The two gates the split PR automation renders: the scan gate (`pr-evaluate.yml`)
    # and the review gate (`pr-review.yml`). `PR automation / gate` is kept for the
    # check runs a pre-split workflow left on today's heads: ignoring them costs
    # nothing, and a green run of an automation that no longer exists must never be
    # counted as a scan that repaired itself.
    "PR evaluate / gate",
    "PR review / gate",
    "PR automation / gate",
    "gate",
    "Merge train / merge",
)
# A required status check names a *check run* — for Actions, a job's `name:` — not the
# workflow that contains it. `DEFAULT_SCAN_WORKFLOWS` above names workflows and must never
# be reused here, however tempting the overlap looks: "CI" and "Docs" are workflows whose
# jobs are called "Lint"/"Build"/"Test (…)" and "Documentation contract", so a ruleset
# requiring "CI" waits for a check that cannot arrive and blocks every merge to the branch
# it protects. Rulesets have no implicit admin override, so that state is not recoverable
# by merging past it — only by editing the ruleset.
#
# These are the jobs the bundled templates render, which is the whole of what a fresh
# install can promise. An adopter's test suite is deliberately absent: vibey-gh ships no
# `ci.yml`, so naming one here would reintroduce exactly the failure above.
DEFAULT_RULESET_CHECKS = (
    "Provenance",
    "Analyze Python",
    "Documentation contract",
)
DEFAULT_INTEGRATION_RULESET_CHECKS = DEFAULT_RULESET_CHECKS + (
    "PR evaluate / gate",
    "PR review / gate",
)
DEFAULT_RELEASE_RULESET_CHECKS = DEFAULT_RULESET_CHECKS
# The repository admin role. A required check can always stop reporting — an outage, an
# exhausted budget, a renamed job, a workflow the repository chose not to install — and
# with no bypass actor that locks the branch outright, because a ruleset (unlike the
# classic branch protection it replaced) never exempts administrators on its own. This
# grants an admin no authority they lack: anyone who can bypass a ruleset can already
# rewrite it. It only removes the detour.
# Bypass actor types the rulesets API identifies by type alone. Every other type is a
# `<type>:<numeric id>` pair, and requiring the id is what keeps a typo from silently
# granting bypass to the wrong team. These two have no id to give: GitHub returns
# `actor_id: null` for them, and sending one is rejected.
IDLESS_BYPASS_ACTOR_TYPES = ("OrganizationAdmin", "DeployKey")

DEFAULT_RULESET_BYPASS_ACTORS = ("RepositoryRole:5",)
# The merge methods a ruleset's pull_request rule can allow, spelled as the API spells them.
RULESET_MERGE_METHODS = ("merge", "squash", "rebase")
# The repository's default squash-commit title and message, spelled as the API spells them.
# `COMMIT_OR_PR_TITLE` is only accepted beside `COMMIT_MESSAGES`, which is GitHub's own
# pairing rule; the empty string is "not managed" and leaves the forge's setting alone.
SQUASH_TITLE_SOURCES = ("PR_TITLE", "COMMIT_OR_PR_TITLE")
SQUASH_MESSAGE_SOURCES = ("PR_BODY", "COMMIT_MESSAGES", "BLANK")
# What GitHub reads as an instruction to run no workflow for a push or a pull request. The
# bracketed forms are matched anywhere in a message; `skip-checks: true` only as a trailer
# line. Spelled here, lower-case, and matched case-insensitively.
SKIP_MARKERS = ("[skip ci]", "[ci skip]", "[no ci]", "[skip actions]", "[actions skip]")
# Managed issue-automation labels. They live here rather than beside the policy because
# `IssueAutomationConfig` defaults name one of them, and configuration must not import
# the module that imports configuration.
SOLVE_LABEL = "vibey-gh:solve"
SOLVING_LABEL = "vibey-gh:solving"
PROPOSED_LABEL = "vibey-gh:solution-proposed"
SOLVE_EXHAUSTED_LABEL = "vibey-gh:solve-exhausted"
SOLVE_BLOCKED_LABEL = "vibey-gh:solve-blocked"
DEFAULT_IGNORED_ISSUE_LABELS = (
    "question",
    "discussion",
    "duplicate",
    "wontfix",
    SOLVE_BLOCKED_LABEL,
)
GOOGLE_ANALYTICS_ID_PATTERN = re.compile(r"^G-[A-Z0-9]+$")
# A GitHub secret name, which is what `${{ secrets.NAME }}` will be rendered around. Only
# this shape is accepted, so a configured name cannot close the expression and append an
# arbitrary one of its own.
SECRET_NAME_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
# Where a repository's automation documentation lives. Deliberately NOT `.github/README.md`:
# GitHub resolves a repository's landing README as `.github/README.md` first and the root
# `README.md` only if that is absent, so requiring the former replaced every adopter's
# product README with maintainer-facing automation notes on their repository's front page.
# Both this project and its first adopter were serving the wrong document, and nothing in
# the file itself could fix it — the name is what GitHub reads.
DEFAULT_AUTOMATION_DOC = ".github/AUTOMATION.md"
# The agent-docs layout every repository this tool manages is expected to carry. These
# files describe the ADOPTER's own project and make it navigable to an agent, so unlike the
# narrative contracts on `DocumentationConfig` — which default to empty and are declared
# per repository — they are a standard worth holding everyone to.
DEFAULT_DOCUMENTATION_FILES = (
    ".claude-plugin/marketplace.json",
    ".claude/settings.json",
    ".claude/skills/README.md",
    ".cursor/rules/project.mdc",
    ".agents/skills/README.md",
    ".agent/rules/project.md",
    ".githooks/README.md",
    DEFAULT_AUTOMATION_DOC,
    "docs/index.md",
    "docs/project.mmd",
    "AGENTS.md",
    "CHANGELOG.md",
    "CLAUDE.md",
    "CODE_OF_CONDUCT.md",
    "CONTRIBUTING.md",
    "GEMINI.md",
    "LICENSE",
    "README.md",
    "SECURITY.md",
    "SUPPORT.md",
)


@dataclass(frozen=True)
class WorkflowNamesConfig:
    """Every workflow name the rendered templates depend on.

    Templates chain by `workflow_run`, which matches a workflow's display NAME.
    Those names were hardcoded, which silently assumed every adopter calls its
    pipeline "CI" and its publish step "Release". vibey-bootstrap names its
    pipeline "CI/CD Pipeline", so the trigger never matched, its channel site
    never deployed, and its Pages URL served a fossil from an older publisher —
    with no error anywhere, because a `workflow_run` trigger that never matches
    simply never runs. The silence is the whole danger.

    Two kinds live here. `ci` and `release` name workflows the ADOPTER owns and
    vibey-gh never renders, so they genuinely differ per repository. The rest
    name vibey-gh's own templates; they are configurable so an adopter may
    rename them, and each template renders its own `name:` from the same field
    the other templates trigger on — so a rename moves both sides at once and
    the chain cannot drift.
    """

    # The adopter's own workflows — vibey-gh renders neither.
    ci: str = "CI"
    release: str = "Release"
    # vibey-gh's own templates.
    provenance: str = "Provenance"
    pr_evaluate: str = "PR evaluate"
    pr_review: str = "PR review"
    merge_train: str = "Merge train"
    promote: str = "Promote"
    release_surfaces: str = "Release surfaces"
    release_repair: str = "Release repair"
    github_release: str = "GitHub Release"
    repository_profile: str = "Repository profile"
    skip_markers: str = "Skip markers"
    changelog: str = "Changelog"
    branch_health: str = "Branch health"
    ruleset_drift: str = "Ruleset drift"


# The forges `[platform] kind` accepts today: the ones with an adapter. `ForgeKind` may name
# more than this (#138), because the standard is written for every forge, but a kind with no
# adapter is refused here, at load, rather than accepted and then quietly driven as forgejo
# by every module that has not moved onto the adapter yet. Every named forge has one today.
# `ForgeSelector.kinds` must equal this, and a test holds them together.
ADAPTED_PLATFORM_KINDS = ("github", "gitlab", "forgejo", "bitbucket")

# A bare host name, optionally with a port: what `gh` takes as `GH_HOST`. No scheme, path,
# user or whitespace, so the value cannot smuggle anything else into the client's reading.
_HOST_RE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?(?::[0-9]{1,5})?")


@dataclass(frozen=True)
class PlatformConfig:
    """Which forge this repository lives on, and where (#138).

    `kind` selects the forge adapter, which is the only code allowed to know what platform
    it is speaking to. The sovereign, self-hosted default is `forgejo` (ADR 0002); `github`,
    `gitlab` and `bitbucket` are declared-only — an adopter writes the kind explicitly. `host` is that
    forge's host. With `forgejo` it defaults to the adapter's own `forgejo.local` (a bare
    self-hosted instance); with `github` the `gh` client's own `github.com` is assumed when
    `host` is empty, so the default changes neither the argv nor the environment of any
    `gh` call. Any other host is handed to the transport it belongs to, so every call the
    adapter makes goes there.

    Only the calls that have moved onto the adapter read this — today the clean-repo
    survey's two forge reads. Every other command still runs `gh` the way it always has,
    which is exactly why a kind without an adapter is refused rather than half-honoured.
    """

    kind: str = ForgeKind.FORGEJO.value
    host: str = ""
    repository: str = ""
    token_env: str = ""

    def __post_init__(self) -> None:
        kinds = tuple(kind.value for kind in ForgeKind)
        if self.kind not in kinds:
            raise ValueError(f"platform.kind must be one of {', '.join(kinds)}: {self.kind!r}")
        if (
            self.kind not in ADAPTED_PLATFORM_KINDS
        ):  # pragma: no cover - enum and adapters move together
            raise ValueError(self.not_adapted(self.kind))
        if not isinstance(self.host, str) or not (self.host == "" or _HOST_RE.fullmatch(self.host)):
            raise ValueError(
                "platform.host must be empty (the adapter's own default) or a bare host name,"
                f" optionally with a port (no scheme or path): {self.host!r}"
            )
        if self.repository and (
            self.repository.startswith("/")
            or self.repository.endswith("/")
            or any(part == "" for part in self.repository.split("/"))
            or any(char.isspace() for char in self.repository)
        ):
            raise ValueError("platform.repository must be a forge namespace such as 'owner/name'")
        if self.token_env and not SECRET_NAME_PATTERN.fullmatch(self.token_env):
            raise ValueError(
                "platform.token_env must be an environment variable name, not a secret"
            )

    @staticmethod
    def not_adapted(kind: str) -> str:
        """The one sentence for a forge the standard names but no adapter drives yet."""
        return (
            f"platform.kind = {kind!r}: the {kind} adapter is not implemented yet; "
            f"vibey-gh drives {', '.join(ADAPTED_PLATFORM_KINDS)} only (#138)"
        )


@dataclass(frozen=True)
class TidyConfig:
    """The clean repo (sub-doctrine 9.a): technical clutter is drag and does not
    accumulate; human messiness is expressly welcome and never touched.

    `enabled` gates the survey's presence in `check --ci` (cloud classes only
    there — an ephemeral runner has no worktrees worth judging). `keep_branches`
    extends the always-kept set beyond the integration and release branches."""

    enabled: bool = True
    keep_branches: tuple[str, ...] = ()
    # Does clutter found by `check --ci` FAIL the build, or is it an advisory line?
    # The verdict is a key rather than a hard-coded judgment (ADR-0018), and it
    # defaults to advisory because the survey judges a repository's ACCUMULATED
    # past: an adopter upgrading into the release that added it would otherwise
    # find its CI red for branches that were already there, over a class of mess
    # no commit in the pull request created. Turn it on once the repository is
    # clean, and clutter can never come back.
    fail_check: bool = False
    # Squash/rebase flows rewrite SHAs, so ancestry cannot prove a merged branch's
    # content landed — the forge deleting the remote branch at merge time is the
    # proof instead. True admits that proof for [gone] locals; false reports them
    # and touches nothing.
    trust_forge_deletions: bool = True


SOCIAL_SIGNAL_KINDS = (
    # Comprehensive to the authentic social-signal classes of the current day
    # (sub-doctrine 4.a). Extend this tuple when the world grows a new REAL one.
    "testimony",  # a person's own words about the work
    "endorsement",  # an institution's backing — a government, a company, a body
    "adoption",  # a named adopter: "this is used by"
    "case-study",  # a written account of real use
    "review",  # a rating or review on a third-party surface
    "community",  # a human-generated count: stars, members, contributors
    "citation",  # scholarly citation of the project's work
    "press",  # media coverage by a named author and outlet
    "contributor",  # a named human who built part of this
    "backer",  # a person or institution that funded the work
    "talk",  # a conference or meetup appearance by a named speaker
    "certification",  # an accreditation issued by a real institution
)


@dataclass(frozen=True)
class SocialSignalEntry:
    """One authentic social signal from one real human agent.

    `agent` names the person or institution whose signal this is; `source` is the
    provenance hyperlink rendered at the point of reference; `human_attested` is the
    operator's own attestation — set by the human who added the entry — that the
    signal is genuine and comes from a real human agent, never a machine. Validation
    refuses an entry without all three: machine-manufactured social proof is false
    witness, and the config layer is the first gate that stops it.
    """

    kind: str
    agent: str
    source: str
    human_attested: bool = False
    # The 4.a amendment — verification expires: the ISO date the operator last
    # verified this signal's authenticity. Required; a claim without a date cannot
    # age, and every authenticity claim must age.
    attested_on: str = ""
    # A signal discovered inauthentic is revoked: it renders nowhere, forever, and
    # can never be re-attested — the tombstone outlives every optimism.
    revoked: bool = False
    quote: str = ""
    role: str = ""
    org: str = ""
    date: str = ""
    value: str = ""


@dataclass(frozen=True)
class SocialSignalsConfig:
    """The social-signals surface (sub-doctrine 4.a): opt-in, forever available.

    Off by default and enabled per repository — but the FEATURE is permanently
    available, at all times and in all places, as the sub-doctrine demands. Every
    rendered signal is 100% authentic and from a real human agent (a person, or an
    institution of persons such as a government); never from a machine.
    """

    enabled: bool = False
    heading: str = "Real people, real words"
    # The 4.a amendment: authenticity is re-verified, never remembered. An
    # attestation older than this blocks the check until a human re-verifies and
    # re-dates it. Zero would mean attestations never age; validation refuses it.
    max_attestation_age_days: int = 365
    entries: tuple[SocialSignalEntry, ...] = ()

    def validate(self) -> None:
        if not self.enabled:
            return
        if self.max_attestation_age_days <= 0:
            raise ValueError(
                "social_signals.max_attestation_age_days must be positive: the 4.a"
                " amendment forbids attestations that never age — authenticity is"
                " re-verified, never remembered"
            )
        import datetime

        for i, e in enumerate(self.entries):
            where = f"social_signals.entries[{i}]"
            if e.revoked:
                if e.human_attested:
                    raise ValueError(
                        f"{where}: revoked and attested cannot coexist — a signal"
                        " discovered inauthentic is removed permanently and can never"
                        " be re-attested, no exceptions ever (4.a amendment)"
                    )
                continue
            if e.kind not in SOCIAL_SIGNAL_KINDS:
                raise ValueError(f"{where}: unknown kind {e.kind!r}; one of {SOCIAL_SIGNAL_KINDS}")
            if not e.agent.strip():
                raise ValueError(f"{where}: every signal names its real human agent")
            if not e.source.startswith("https://"):
                raise ValueError(f"{where}: source must be an https provenance link")
            if not e.human_attested:
                raise ValueError(
                    f"{where}: human_attested = true is the operator's own attestation that"
                    " this signal is genuine and from a real human agent, never a machine —"
                    " an entry without it does not render (sub-doctrine 4.a)"
                )
            try:
                attested = datetime.date.fromisoformat(e.attested_on)
            except ValueError:
                raise ValueError(
                    f"{where}: attested_on must be the ISO date the human last verified"
                    " this signal — a claim without a date cannot age, and every"
                    " authenticity claim must age (4.a amendment)"
                ) from None
            age = (datetime.datetime.now(datetime.UTC).date() - attested).days
            if age > self.max_attestation_age_days:
                raise ValueError(
                    f"{where}: attestation is {age} days old, past"
                    f" max_attestation_age_days={self.max_attestation_age_days} —"
                    " a past-authentic signal is never assumed presently authentic;"
                    " re-verify and re-date attested_on (4.a amendment)"
                )
        if self.entries == ():
            raise ValueError("social_signals.enabled with no entries renders nothing honest")


def _unique_nonempty(name: str, values: tuple[str, ...]) -> None:
    if any(not value.strip() for value in values):
        raise ValueError(f"{name} entries must be non-empty")
    if len(set(values)) != len(values):
        raise ValueError(f"{name} entries must be unique")


@dataclass(frozen=True)
class PrAutomationObservabilityConfig:
    sanitized_progress: bool = True
    archive_execution_file: bool = True
    allow_private_full_output: bool = False


@dataclass(frozen=True)
class PrAutomationFallbackConfig:
    """A local model that reviews when the paid path returns no verdict at all.

    An exhausted API key fails the review job before the model ever runs, and because the
    gate is a required check that turns a billing problem into a hard stop on every pull
    request. This runs a local model on a self-hosted runner in that case only — never in
    place of a review that actually ran and returned findings.

    ON by default, per sub-doctrine 8.a: the sovereign path is the PREFERENCE, so it may not
    be the one that has to be opted into while the paid lane runs automatically. That is safe
    without a self-hosted runner because the HEARTBEAT gates scheduling, not this flag — a
    repository with no fresh `heartbeat_ref` simply never offers the lane, so a default of
    true costs an adopter nothing until they stand a runner up deliberately.

    The runner still deserves care once it exists: GitHub says self-hosted runners should
    "almost never be used for public repositories" because any user can open a pull request
    against them. `trusted_only` keeps fork pull requests away from it entirely, and leaving
    that true is what makes the configuration defensible on a public repository.
    """

    enabled: bool = True
    runner_label: str = "vibey-local"
    # Where the sovereign lane runs. Empty: a self-hosted runner carrying `runner_label`,
    # its readiness read from the heartbeat. A GitHub-hosted runner label (e.g.
    # "ubuntu-24.04-arm"): the job pulls `model` onto that runner and is always ready,
    # because a hosted runner cannot be offline (the operator's decision, 2026-10-03:
    # every CI job on GitHub-hosted runners). Slower than a local accelerator, so the
    # deadline rates below must describe the hosted CPU, not the operator's machine.
    runs_on: str = ""
    model: str = "gpt-oss:20b"
    base_url: str = "http://127.0.0.1:11434"
    trusted_only: bool = True
    max_diff_chars: int = 60000
    # The most characters of `context_paths` documents a WHOLE review is shown, whatever
    # the window would allow. Its own key, never `max_diff_chars`: tied to the diff's
    # 60,000, this repository's two pages already took 59,607 of it, and a few hundred more
    # characters of README cut a page and turned every gate red. 120,000 is about twice what
    # those two pages hold today; the window, not this, is what usually binds.
    max_document_chars: int = 120000
    timeout_seconds: int = 600
    # The whole sovereign review job's wall-clock cap, in minutes: the rendered
    # `timeout-minutes` of `review-sovereign`. The paid review is declared `needs:` that job,
    # so this is also the most a slow lane can delay the paid verdict. 325 is what the
    # template carried before it was a key; a job that hits the cap yields no verdict and
    # the fallback decides, never a pass.
    job_timeout_minutes: int = 325
    heartbeat_ref: str = "refs/vibey-gh/sovereign-heartbeat"
    heartbeat_max_age_minutes: int = 15
    # The documents the sovereign lane judges the documentation contract against when it
    # answers the WHOLE review because no paid review is declared (8.b). Fetched read-only
    # from the exact head through the contents API -- never a checkout -- and handed to the
    # model beside the diff, so the opening and onboarding judgments are made on the pages
    # they are about. A path absent at that head is skipped and the verdict says which
    # documents it saw.
    context_paths: tuple[str, ...] = ("README.md", "docs/index.md")
    # The model's window, as this host measured it -- never a number compiled into the
    # sizer. A request is sized from everything it sends and refused, or its optional
    # documents trimmed, rather than sent over this: left to its defaults Ollama does not
    # refuse an oversized prompt, it cuts it to about half the window and answers about
    # the rest. 65536 is what docs/plans/qwenstorm-3.0.0/bench/host-tuning.toml chose for
    # gpt-oss:20b. Kept equal to `vibey.infrastructure.gh.fit`'s defaults by a test.
    context_window: int = 65536
    # Room kept free for the model's reasoning AND its answer. #1090's whole review read its
    # whole 31,765-token prompt and then ran out of room to answer in the 1,004 tokens a
    # 32,768 window left it; re-run with room, it spent 3,676 tokens on both at default
    # reasoning (471 with `think = "low"`). Sent as the request's `num_predict`, so the room
    # promised is the room taken: before, nothing capped the answer, and PR #1312's first part
    # reasoned ~9,950 tokens past an 8,192 reserve until a fixed timeout cut it off, twice.
    # Measured on the operator's host's Ollama log (2026-09-30/10-01, gpt-oss:20b reviews):
    # answers finished at up to 11,832 tokens and cut-off ones had reached 15,578, so the
    # default is 16,384 -- and one that needs more is refused as `done_reason=length`, named.
    reasoning_reserve_tokens: int = 16384
    # Characters per token when estimating a prompt: pessimistic for prose and code
    # (measured: 3.95), optimistic for dense text such as a lockfile (about 2.1). The
    # estimate only decides what to trim; truncation is refused by the request itself.
    chars_per_token: int = 3
    # Ollama's `think` for a reasoning model: "low", "medium" or "high", or empty to send
    # nothing and keep the model's default. Empty by default: on #1090 "low" returned the
    # same verdict in an eighth of the tokens, but one sample is not a fidelity study.
    think: str = ""
    # The most parts a diff too large for one request is reviewed in. #1238's diff (~57,195
    # tokens) did not fit a 65,536-token window beside its instructions and the reasoning
    # reserve, and every pull request that large went to a human. Split by file and then by
    # hunk, each part is its own request held to the same guards, and a pass needs every
    # part to pass. Past this many parts the lane refuses and a human is asked, with the
    # reason; 1 never splits. Bounds the time a review may take: at most this many requests,
    # each up to its deadline (below) after up to `slot_wait_seconds` for the slot, each
    # retried as below.
    max_chunks: int = 6
    # Whether a hunk that only adds lines -- a new file's `@@ -0,0 +1,N @@`, or an insertion
    # -- and is too large for one part is split between lines into labelled pieces, each a
    # part held to every guard above, rather than refused. The 3.1.0 promotion gave no
    # verdict because a new 136,308-character file was one hunk, so any pull request adding
    # a large file went to a human. A hunk with context or removed lines is never split, and
    # one line too long for a part alone is still refused. false restores the refusal.
    split_added_hunks: bool = True
    # Further attempts after the model could not be reached, or was serving other work past
    # `slot_wait_seconds` -- never after a refusal or an answer that could not be read, and
    # never after a request that started on a free slot and then ran past its deadline: at
    # temperature 0 the same request reads and reasons the same way again (PR #1312's two
    # attempts generated 9,943 and 10,017 tokens before the same cut-off). #1241 went to a
    # human on one "timed out". 0 never retries.
    retries: int = 1
    # The wait before the first retry, doubled before each one after it.
    retry_backoff_seconds: int = 30
    # A request's deadline, scaled with what it sends and what it may generate rather than
    # one fixed number: `prompt tokens / prompt_tokens_per_second + reasoning_reserve_tokens /
    # output_tokens_per_second`, never under `timeout_seconds`. Measured 2026-10-01 on the
    # operator's host (Apple M5, 24 GB, gpt-oss:20b, Ollama's llama-server log): a
    # 46,222-token prompt took 145s to read (319 tokens/s) and a 57,227-token one 241s (237/s)
    # -- the rate falls as the prompt grows -- and answers came at 22.3-22.6 tokens/s. A
    # fixed 600s could not hold PR #1312's first part: 145s to read, then 455s of reasoning,
    # cut off unfinished. Both rounded down from what was measured; re-measure on another
    # host. 0 for both keeps the fixed `timeout_seconds`.
    prompt_tokens_per_second: int = 200
    output_tokens_per_second: int = 20
    # How long a request may wait for the model to come free before it is sent: a one-token
    # request at the same window goes first, and the review is sent only once it answers, so
    # a review queued behind another client's request is told apart from one the model is
    # slow on. The host's model serves one request at a time (its log: `n_slots = 1`), and on
    # 2026-09-30 a review sat ~10 minutes behind another client's and was then cut off 13
    # seconds into its own work, reported as a timeout. Past this wait the request is coded
    # `model_busy` and retried as above. 900 is the longest request any client of that host
    # was seen to hold the model (15m0s). 0 sends at once, without waiting.
    slot_wait_seconds: int = 900
    # Whether the review is also handed the full text, at the exact head, of the files the
    # diff changes -- as REFERENCE ONLY, never as something to judge. Measured 2026-10-01:
    # every one of five "blocking" findings checked was a false positive about unchanged
    # code just outside the diff ("ProcessReaper is not imported" -- it is, at lines 51-56
    # of that file), because the model saw the diff and nothing around it. Off by default,
    # so an adopter's review is unchanged until it declares this.
    source_context: bool = False
    # The most characters of those files one request is shown, whatever the window would
    # allow. Sources take only what is left after the diff and the declared documents --
    # the smallest kept whole, the rest sharing what is left, each cut to its head and the
    # lines around its changes -- and a source cut or left out is named in
    # the prompt but never makes a verdict partial -- they are reference, not the contract.
    max_source_chars: int = 60000
    # The most changed files fetched, and the largest one, in bytes, that is kept. A
    # sweep's hundreds of files, or a generated file, is not worth a runner's bandwidth.
    max_source_files: int = 30
    max_source_file_bytes: int = 1000000
    # Changed files never fetched as sources, as shell glob patterns matched against the
    # path and against its last component: lockfiles, minified and generated text, and
    # the binary formats a review can never read. A binary file that slips past is still
    # dropped, by its NUL bytes.
    source_exclude: tuple[str, ...] = (
        "*.lock",
        "*-lock.json",
        "*-lock.yaml",
        "go.sum",
        "*.min.js",
        "*.min.css",
        "*.map",
        "*.svg",
        "*.png",
        "*.jpg",
        "*.jpeg",
        "*.gif",
        "*.ico",
        "*.pdf",
        "*.woff",
        "*.woff2",
        "*.ttf",
        "*.zip",
        "*.gz",
    )

    def __post_init__(self) -> None:
        if not isinstance(self.runs_on, str) or (
            self.runs_on and not _RUNNER_LABEL_RE.fullmatch(self.runs_on)
        ):
            raise ValueError(
                "pr_automation.fallback.runs_on must be empty (self-hosted) or one GitHub-hosted"
                f" runner label: {self.runs_on!r}"
            )
        _unique_nonempty("pr_automation.fallback.source_exclude", self.source_exclude)
        for pattern in self.source_exclude:
            # Word-split and used as a `case` pattern in the workflow's shell, so held to
            # the characters a path glob needs and nothing a shell or YAML would read.
            if not _SOURCE_PATTERN_RE.fullmatch(pattern):
                raise ValueError(
                    "pr_automation.fallback.source_exclude entries must be plain glob"
                    f" patterns (letters, digits and . _ - / * ? [ ]): {pattern!r}"
                )
        _unique_nonempty("pr_automation.fallback.context_paths", self.context_paths)
        for entry in self.context_paths:
            # Word-split in the workflow's shell loop and spliced into a contents-API URL,
            # so the shape is held tight: repository-relative, never climbing, no glob, no
            # whitespace, no query.
            if (
                entry.startswith(("/", "~"))
                or ".." in Path(entry).parts
                or any(char.isspace() or char in "*?[]#&=" for char in entry)
            ):
                raise ValueError(
                    "pr_automation.fallback.context_paths entries must be plain"
                    f" repository-relative paths: {entry!r}"
                )
        if not self.enabled:
            return
        for name, value in (
            ("runner_label", self.runner_label),
            ("model", self.model),
            ("base_url", self.base_url),
        ):
            if not value.strip():
                raise ValueError(f"pr_automation.fallback.{name} must not be empty")
        if self.max_diff_chars < 1000:
            raise ValueError("pr_automation.fallback.max_diff_chars must be at least 1000")
        if type(self.max_document_chars) is not int or self.max_document_chars < 1000:
            raise ValueError(
                "pr_automation.fallback.max_document_chars must be a whole number, at least 1000"
            )
        if not 30 <= self.timeout_seconds <= 3600:
            raise ValueError("pr_automation.fallback.timeout_seconds must be between 30 and 3600")
        if type(self.job_timeout_minutes) is not int or not 10 <= self.job_timeout_minutes <= 350:
            raise ValueError(
                "pr_automation.fallback.job_timeout_minutes must be a whole number from 10 to 350"
            )
        if not self.heartbeat_ref.startswith("refs/"):
            raise ValueError("pr_automation.fallback.heartbeat_ref must be a full refs/ path")
        if self.heartbeat_ref.startswith("refs/heads/"):
            raise ValueError(
                "pr_automation.fallback.heartbeat_ref must not be a branch — a heartbeat"
                " under refs/heads/ becomes a branch every tidy pass has to reason about"
            )
        if self.heartbeat_ref.startswith("refs/tags/"):
            raise ValueError(
                "pr_automation.fallback.heartbeat_ref must not be a tag — every clone fetches"
                " tags, a release is cut from them, and the pre-push gate judges every tag in"
                " full, so a heartbeat there could never be published through it"
            )
        if not 1 <= self.heartbeat_max_age_minutes <= 1440:
            raise ValueError(
                "pr_automation.fallback.heartbeat_max_age_minutes must be between 1 and 1440"
            )
        if not 4096 <= self.context_window <= 1_048_576:
            raise ValueError(
                "pr_automation.fallback.context_window must be between 4096 and 1048576"
            )
        if not 1024 <= self.reasoning_reserve_tokens < self.context_window // 2:
            raise ValueError(
                "pr_automation.fallback.reasoning_reserve_tokens must be at least 1024 and"
                " under half of context_window, so a prompt still fits beside it"
            )
        # A whole number from 1 to 8 (`vibey.infrastructure.gh.fit.MAX_CHARS_PER_TOKEN`, kept equal by a
        # test). `type(...) is int`: TOML hands a float or a bool through unchanged, and a
        # nan compares false against both bounds.
        if type(self.chars_per_token) is not int or not 1 <= self.chars_per_token <= 8:
            raise ValueError(
                "pr_automation.fallback.chars_per_token must be a whole number from 1 to 8"
            )
        if self.think not in ("", "low", "medium", "high"):
            raise ValueError(
                f"pr_automation.fallback.think must be empty, low, medium or high: {self.think!r}"
            )
        # `type(...) is int` throughout: TOML hands a float or a bool through unchanged.
        if type(self.max_chunks) is not int or not 1 <= self.max_chunks <= 64:
            raise ValueError(
                "pr_automation.fallback.max_chunks must be a whole number from 1 to 64"
            )
        if type(self.split_added_hunks) is not bool:
            raise ValueError("pr_automation.fallback.split_added_hunks must be true or false")
        if type(self.retries) is not int or not 0 <= self.retries <= 5:
            raise ValueError("pr_automation.fallback.retries must be a whole number from 0 to 5")
        if (
            type(self.retry_backoff_seconds) is not int
            or not 0 <= self.retry_backoff_seconds <= 600
        ):
            raise ValueError(
                "pr_automation.fallback.retry_backoff_seconds must be a whole number from 0 to 600"
            )
        for name in ("prompt_tokens_per_second", "output_tokens_per_second"):
            rate = getattr(self, name)
            if type(rate) is not int or not 0 <= rate <= 1_000_000:
                raise ValueError(
                    f"pr_automation.fallback.{name} must be a whole number from 0 to 1000000"
                )
        # One without the other is half a deadline: a request whose reading is scaled but
        # whose answer is not would be cut off mid-reasoning exactly as before.
        if (self.prompt_tokens_per_second == 0) != (self.output_tokens_per_second == 0):
            raise ValueError(
                "pr_automation.fallback.prompt_tokens_per_second and output_tokens_per_second"
                " must both be set, or both be 0 for the fixed timeout_seconds"
            )
        if type(self.slot_wait_seconds) is not int or not 0 <= self.slot_wait_seconds <= 3600:
            raise ValueError(
                "pr_automation.fallback.slot_wait_seconds must be a whole number from 0 to 3600"
            )
        if type(self.source_context) is not bool:
            raise ValueError("pr_automation.fallback.source_context must be true or false")
        if type(self.max_source_chars) is not int or self.max_source_chars < 1000:
            raise ValueError(
                "pr_automation.fallback.max_source_chars must be a whole number, at least 1000"
            )
        if type(self.max_source_files) is not int or not 1 <= self.max_source_files <= 300:
            raise ValueError(
                "pr_automation.fallback.max_source_files must be a whole number from 1 to 300"
            )
        if type(self.max_source_file_bytes) is not int or self.max_source_file_bytes < 1000:
            raise ValueError(
                "pr_automation.fallback.max_source_file_bytes must be a whole number >= 1000"
            )


@dataclass(frozen=True)
class ReviewCanaryConfig:
    """The offline canary that measures whether the sovereign review catches real defects.

    `vibey-gh review-canary run` hands every case of `corpus` -- a diff against this
    repository's own code with one planted defect, or a clean control -- to the same
    `local-review` the pull-request review runs, with every `[pr_automation.fallback]`
    setting, and records recall and the false-positive rate in `ledger`. A 2026-09-30 audit
    found the cheap `think = "low"` review passing every pull request the gate had blocked;
    nobody had measured whether any setting blocks a real defect. These keys say where the
    measurement lives and what a measurement must show before anything may rely on it.

    Nothing reads the floor to approve anything yet: `vibey-gh review-canary status` only
    reports whether the latest measurement meets it, for the approver that will.
    """

    # The corpus, the append-only ledger of measurements, and the page whose generated block
    # shows the latest one -- repository-relative. An empty `report` renders nowhere.
    corpus: str = "docs/architecture/evidence/review-canary/corpus.toml"
    ledger: str = "docs/architecture/evidence/review-canary/ledger.jsonl"
    report: str = ""
    # How far, in lines, a finding's `line` may sit from the planted lines and still be about
    # them. A model counts lines in a diff it read as text; three is a hunk's own context.
    line_tolerance: int = 3
    # The normal quantile of the Wilson intervals: 1.96 is 95% two-sided.
    confidence_z: float = 1.96
    # The floor a measurement must clear before an approver may lean on the review: the
    # Wilson LOWER bound of recall at least this, and the Wilson UPPER bound of the
    # false-positive rate at most that -- both bounds taken in the direction that is harder
    # to meet, so a small corpus cannot clear the floor on luck. 0.5 asks for confidence
    # that the review blocks more than half of planted defects for the right reason, which
    # a rubber stamp cannot show and which 27 defects can (19 caught clears it). The
    # false-positive ceiling is a cost, not a safety bound -- a blocked correct change goes
    # to a human -- so it is there to refuse a gate that earns its recall by blocking
    # everything: at 0.5, three false positives in 14 controls still clear it, all 14 do not.
    min_recall_lower_bound: float = 0.5
    max_false_positive_upper_bound: float = 0.5
    # How old the latest measurement may be, in days, before `status` stops vouching for it:
    # a weekly run, and one missed week.
    max_age_days: int = 14
    # The smallest corpus that is called a measurement at all: `run` refuses a corpus under
    # these, so recall is never reported off three cases.
    min_defects: int = 24
    min_classes: int = 8
    min_controls: int = 8
    # How many parts `review-canary.yml` cuts a measurement into, each its own job on a
    # GitHub-hosted runner (`vibey-gh review-canary run --shard I/N`), merged back into one
    # ledger line by `vibey-gh review-canary merge`. A hosted job may run 360 minutes at
    # most, and on a hosted runner's CPU one case takes ~10-30 minutes but may run to its
    # deadline (below) -- over two hours. Size it so a job's cases fit even if every one
    # runs to its deadline, or a slow week loses the whole measurement. 1 is one job; at
    # most 256, a matrix's limit.
    shards: int = 1
    # The deadline rates (`[pr_automation.fallback] prompt_tokens_per_second` and
    # `output_tokens_per_second`) the canary's reviews run with instead of the review's own,
    # because the canary runs on other hardware than the review: the review's were measured
    # on the operator's Apple M5, and a hosted runner's CPU reads and answers several times
    # slower, so the M5's deadlines would cut its reviews off and count them as no verdict.
    # They change only when a request gives up -- never what it judges, so `status` still
    # compares the settings that do. 0 for both keeps the review's own.
    prompt_tokens_per_second: int = 0
    output_tokens_per_second: int = 0

    def __post_init__(self) -> None:
        for name in ("corpus", "ledger"):
            if not str(getattr(self, name)).strip():
                raise ValueError(f"pr_automation.review_canary.{name} must be a path")
        for name in ("corpus", "ledger", "report"):
            value = getattr(self, name)
            if (
                not isinstance(value, str)
                or value.startswith(("/", "~"))
                or ".." in PurePosixPath(value).parts
            ):
                raise ValueError(
                    f"pr_automation.review_canary.{name} must be a repository-relative path"
                )
        if type(self.line_tolerance) is not int or not 0 <= self.line_tolerance <= 50:
            raise ValueError(
                "pr_automation.review_canary.line_tolerance must be a whole number from 0 to 50"
            )
        if not _real(self.confidence_z) or not 0 < self.confidence_z <= 5:
            raise ValueError("pr_automation.review_canary.confidence_z must be above 0, at most 5")
        for name in ("min_recall_lower_bound", "max_false_positive_upper_bound"):
            value = getattr(self, name)
            if not _real(value) or not 0 <= value <= 1:
                raise ValueError(f"pr_automation.review_canary.{name} must be from 0 to 1")
        for name in ("max_age_days", "min_defects", "min_classes", "min_controls"):
            value = getattr(self, name)
            if type(value) is not int or value < 1:
                raise ValueError(f"pr_automation.review_canary.{name} must be a whole number >= 1")
        if type(self.shards) is not int or not 1 <= self.shards <= 256:
            raise ValueError(
                "pr_automation.review_canary.shards must be a whole number from 1 to 256"
            )
        for name in ("prompt_tokens_per_second", "output_tokens_per_second"):
            value = getattr(self, name)
            if type(value) is not int or value < 0:
                raise ValueError(f"pr_automation.review_canary.{name} must be a whole number >= 0")
        if (self.prompt_tokens_per_second == 0) != (self.output_tokens_per_second == 0):
            raise ValueError(
                "pr_automation.review_canary.prompt_tokens_per_second and"
                " output_tokens_per_second must both be set, or both be 0 for the review's own"
            )

    @classmethod
    def from_table(cls, table: Mapping[str, object]) -> ReviewCanaryConfig:
        """The configuration `[pr_automation.review_canary]` declares, every key it leaves
        out at its default. A key this table does not know is refused, never ignored: a
        misspelt floor read as the default would loosen it in silence."""
        known = {field.name for field in dataclasses.fields(cls)}
        unknown = sorted(set(table) - known)
        if unknown:
            raise ValueError(f"pr_automation.review_canary does not know {', '.join(unknown)}")
        return cls(**table)  # type: ignore[arg-type]


def _real(value: object) -> bool:
    """A finite int or float, never a bool -- TOML hands each through unchanged.

    Module-level because two configuration classes' validations share it and it holds no
    state; it is a predicate, not a behaviour of either."""
    return isinstance(value, int | float) and not isinstance(value, bool) and math.isfinite(value)


# A `source_exclude` pattern: the characters a path glob needs, and nothing a shell or a
# YAML scalar would read as anything else.
_SOURCE_PATTERN_RE = re.compile(r"[A-Za-z0-9._/*?\[\]-]+")

_RUNNER_SLUG_RE = re.compile(r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$")
# One GitHub runner label, and one Ollama model name: both are rendered into workflow
# YAML and shell, so neither may carry anything but the characters a name needs.
_RUNNER_LABEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_OLLAMA_MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*(:[A-Za-z0-9._-]+)?$")
# A model id as an OpenAI-compatible router spells it: a vendor or namespace, a slash, a
# model, and an optional `:tag`. Rendered into a workflow's env and a compose environment.
_PR_AF_MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*(:[A-Za-z0-9._-]+)?$")
# A full commit, never a branch: third-party code is checked out with a token that can
# write the pull request, so the exact tree must be a reviewed value in this repository.
_PR_AF_COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
_RUNNER_PREFIX_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.-]*$")
_RUNNER_VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
_EGRESS_HOST_RE = re.compile(r"^[a-z0-9*][a-z0-9*.-]*$")
# What a job container may reach through the egress gate, on port 443 (ADR-0083, 2026-10-09):
# GitHub and the stores it serves artifacts and releases from, and PyPI. Nothing here is a host
# the agent could write to without a credential it does not hold.
# Domains whose subdomains are handed out to anyone, so a wildcard over them allows hosts an
# attacker controls. Not a public-suffix list: a guard against the obvious overbroad entry,
# not against every one (a country-code second level like `co.uk` is caught by shape).
_SHARED_HOSTING = frozenset(
    {
        "windows.net", "azurewebsites.net", "azureedge.net", "amazonaws.com", "cloudfront.net",
        "appspot.com", "googleusercontent.com", "web.app", "firebaseapp.com", "github.io",
        "gitlab.io", "herokuapp.com", "vercel.app", "netlify.app", "pages.dev", "workers.dev",
        "onrender.com", "fly.dev", "glitch.me", "repl.co", "replit.app", "ngrok.io",
        "ngrok-free.app", "trycloudflare.com", "blogspot.com", "wordpress.com", "s3.amazonaws.com",
    }
)  # fmt: skip
_EGRESS_ALLOW = (
    "github.com",
    "api.github.com",
    "codeload.github.com",
    "*.githubusercontent.com",
    "*.pkg.github.com",
    "ghcr.io",
    # GitHub's own artifact storage accounts, named exactly: a wildcard here would also match
    # `productionresultssaz.blob.core.windows.net`, an account name anyone can register, and
    # so be a place for a job's shell to send data.
    *(f"productionresultssa{n}.blob.core.windows.net" for n in range(20)),
    "pypi.org",
    "files.pythonhosted.org",
)


@dataclass(frozen=True)
class RunnersConfig:
    """The sovereign review runner this repository registers, declared (sub-doctrine 12.c).

    `[pr_automation.fallback]` says a sovereign lane exists and which label it schedules
    onto; this says how the machine that serves it is stood up -- which repository it
    registers with, what its LaunchAgent is called, where its supervisor lives, and which
    credential it may use. `vibey-gh runner install` renders all of it from here, so the
    runner can be restored from a clone rather than from one operator's home directory.
    The label is `[pr_automation.fallback] runner_label` and is never declared twice (10.e).
    """

    # owner/name the runner registers with. Empty derives it from `[platform] repository`,
    # so a repository that already names itself there says nothing twice.
    repository: str = ""
    # The launchd Label is `<unit_prefix>-<repository name>`. A prefix rather than a whole
    # label so `runner cleanup` can find every agent this family ever installed, including
    # ones for repositories the tree no longer declares.
    unit_prefix: str = "org.vibey.runner"
    # Where the supervisor, its Dockerfile and entrypoint are installed on the host.
    install_dir: str = "~/.local/share/vibey-runner"
    launch_agents_dir: str = "~/Library/LaunchAgents"
    log_dir: str = "~/Library/Logs"
    # The runner's OWN gh configuration: a file-based login made with
    # `gh auth login --insecure-storage`, separate from the operator's keyring login,
    # holding a fine-grained token scoped to this one repository.
    gh_config_dir: str = "~/.config/gh-runner"
    image: str = "vibey-runner:latest"
    # The actions/runner release the image is built from; the Dockerfile has no default.
    runner_version: str = "2.337.0"
    # The model endpoint as the CONTAINER sees it. The host side is
    # `[pr_automation.fallback] base_url`; only the name of the host differs.
    container_model_url: str = "http://host.docker.internal:11434"
    # The egress gate (ADR-0083, 2026-10-09). On, the job container sits on a Docker network
    # with no route out, and the only things it can reach are a gate container that forwards
    # the model server's four endpoints and `CONNECT`s to `egress_allow` on 443. Off, it
    # reaches every port on the host through `host-gateway` -- which is how an agent's shell
    # reached the host's Postgres and RabbitMQ, because the agent's `allow_network=False` is an
    # environment variable, not a boundary. Turn it off only for a runner that holds nothing.
    egress_gate: bool = True
    # The gate's container name, which is also its DNS name on the internal network and the
    # host the job's proxy and model URL point at; and the network's name.
    egress_name: str = "vibey-egress"
    egress_network: str = "vibey-runner-net"
    # Host patterns the gate will tunnel to on 443 (`fnmatch`; `*` only in the first label).
    egress_allow: tuple[str, ...] = _EGRESS_ALLOW
    # Refuse to hold a laptop awake on battery just to idle-poll for a job.
    require_ac: bool = True
    # launchd's ThrottleInterval: every refusal resolves on a human timescale.
    throttle_seconds: int = 120
    # Consecutive runner failures before the supervisor stops rather than spins.
    max_failures: int = 5
    # How long `runner install --load` waits for launchd to finish taking the old supervisor
    # down before it loads the new one. `launchctl bootout` returns while the service is still
    # being torn down (the supervisor traps TERM, removes the egress gate and reaps runners), and
    # a `bootstrap` into that window fails with exit 5, "Input/output error". Seconds.
    launchd_settle_seconds: int = 60
    # launchd starts a job with a near-empty PATH; docker and gh must be reachable from it.
    # The heartbeat timer runs with the same PATH, and git must be reachable from it too.
    path: str = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
    # The heartbeat timer (`vibey-gh heartbeat install`, ADR-0060). Which service manager
    # runs it: "launchd", "systemd", or empty to pick by platform (macOS launchd, Linux
    # systemd).
    heartbeat_scheduler: str = ""
    # Minutes between beats. 0 takes half of `[pr_automation.fallback]
    # heartbeat_max_age_minutes`; anything over half is refused at install, so one missed
    # beat never stales the lane.
    heartbeat_interval_minutes: int = 0
    # The interpreter the timer runs `python -m vibey.cli.gh.cli` with, and the one the clone's
    # pre-push hook asks for its scope decision. The default is where `uv tool install vibey-engine`
    # puts it on macOS and Linux alike; empty is the one running the install. Either way it,
    # and the vibey_gh it imports, must live outside any temporary directory and any git work
    # tree -- which is why `uv run` inside a checkout cannot be it.
    heartbeat_python: str = "~/.local/share/uv/tools/vibey-engine/bin/python"
    # Where the timer logs and records each beat. Empty is `log_dir` under launchd and
    # `~/.local/state/vibey-gh` under systemd.
    heartbeat_log_dir: str = ""
    # The repository the heartbeat timer owns and pushes from: a clone with no working tree,
    # the repository's remote, the runner's own credential and a pre-push gate rendered by
    # the timer's own vibey-gh. Empty is `<install_dir>/heartbeat-<repository name>`, durable
    # beside the runner's files. Refused under a temporary directory or inside a checkout.
    heartbeat_clone_dir: str = ""
    # Where the systemd user units are written.
    systemd_user_dir: str = "~/.config/systemd/user"

    @staticmethod
    def _egress_problem(pattern: str) -> str:
        """Why an allowlist entry is refused, or "". An entry is an exact host name, or `*.`
        and a domain: the wildcard is the WHOLE first label (never `prefix*`, which matches a
        name anyone can register), and the domain must not be a shared-hosting one or a
        country-code second level, where the wildcard would allow hosts an attacker controls."""
        if _EGRESS_HOST_RE.fullmatch(pattern) is None:
            return "must be lower-case letters, digits, dots, dashes and one leading `*.`"
        labels = pattern.split(".")
        if len(labels) < 2 or "" in labels:
            return "must be a host name with at least two labels"
        if any("*" in label for label in labels[1:]) or ("*" in labels[0] and labels[0] != "*"):
            return "a wildcard may only be a whole first label (`*.example.com`)"
        if labels[0] == "*":
            base = labels[1:]
            domain = ".".join(base)
            if len(base) < 2:
                return "a wildcard over a whole top-level domain allows every host under it"
            if len(base[-1]) == 2 and len(base[-2]) <= 3:
                return "a wildcard over a country-code second level (`co.uk`) allows every host"
            if any(domain == shared or domain.endswith("." + shared) for shared in _SHARED_HOSTING):
                return f"a wildcard over {domain} allows hosts anyone can register"
        return ""

    @property
    def model_url_in_container(self) -> str:
        """The model endpoint as the job container sees it: the gate's forwarder while the
        gate is on (the host's own address is unreachable from the internal network), else
        `container_model_url`. One answer, so the URL is never declared twice (10.e)."""
        return f"http://{self.egress_name}:11434" if self.egress_gate else self.container_model_url

    def __post_init__(self) -> None:
        if self.repository and not _RUNNER_SLUG_RE.fullmatch(self.repository):
            raise ValueError(f"runners.repository must be owner/name: {self.repository!r}")
        if not _RUNNER_PREFIX_RE.fullmatch(self.unit_prefix):
            raise ValueError(
                "runners.unit_prefix must be letters, digits, dots and dashes:"
                f" {self.unit_prefix!r}"
            )
        for name in (
            "install_dir",
            "launch_agents_dir",
            "log_dir",
            "gh_config_dir",
            "systemd_user_dir",
        ):
            value = getattr(self, name)
            if not value.startswith(("/", "~/")):
                raise ValueError(f"runners.{name} must be absolute or start with ~/: {value!r}")
        for name in ("heartbeat_python", "heartbeat_log_dir", "heartbeat_clone_dir"):
            value = getattr(self, name)
            if value and not value.startswith(("/", "~/")):
                raise ValueError(
                    f"runners.{name} must be empty, absolute, or start with ~/: {value!r}"
                )
        if self.heartbeat_scheduler not in ("", "launchd", "systemd"):
            raise ValueError(
                "runners.heartbeat_scheduler must be empty, launchd or systemd:"
                f" {self.heartbeat_scheduler!r}"
            )
        # `type(...) is int`: TOML hands a float or a bool through unchanged.
        if (
            type(self.heartbeat_interval_minutes) is not int
            or not 0 <= self.heartbeat_interval_minutes <= 720
        ):
            raise ValueError("runners.heartbeat_interval_minutes must be a whole number 0-720")
        if self.shares_operator_gh_dir(Path(os.path.expanduser("~")), os.environ):
            raise ValueError(
                f"runners.gh_config_dir {self.gh_config_dir!r} must be a directory of its own,"
                " not gh's default (whose login the macOS keyring holds, where launchd cannot"
                " read it)"
            )
        for name in ("image", "path"):
            if not getattr(self, name).strip():
                raise ValueError(f"runners.{name} must not be empty")
        if not _RUNNER_VERSION_RE.fullmatch(self.runner_version):
            raise ValueError(f"runners.runner_version must be X.Y.Z: {self.runner_version!r}")
        if type(self.egress_gate) is not bool:
            raise ValueError("runners.egress_gate must be true or false")
        for name in ("egress_name", "egress_network"):
            if not _RUNNER_PREFIX_RE.fullmatch(getattr(self, name)):
                raise ValueError(
                    f"runners.{name} must be letters, digits, dots and dashes:"
                    f" {getattr(self, name)!r}"
                )
        # TOML hands a list through; a frozen dataclass is rebuilt, not edited.
        object.__setattr__(self, "egress_allow", tuple(self.egress_allow))
        if self.egress_gate and not self.egress_allow:
            raise ValueError(
                "runners.egress_allow must name at least one host while the gate is on"
            )
        for pattern in self.egress_allow:
            problem = self._egress_problem(str(pattern))
            if problem:
                raise ValueError(f"runners.egress_allow {pattern!r}: {problem}")
        if not self.container_model_url.startswith(("http://", "https://")):
            url = self.container_model_url
            raise ValueError(f"runners.container_model_url must be an http(s) URL: {url!r}")
        if not 10 <= self.throttle_seconds <= 3600:
            raise ValueError("runners.throttle_seconds must be between 10 and 3600")
        if not 1 <= self.max_failures <= 100:
            raise ValueError("runners.max_failures must be between 1 and 100")
        if (
            type(self.launchd_settle_seconds) is not int
            or not 0 <= self.launchd_settle_seconds <= 600
        ):
            raise ValueError("runners.launchd_settle_seconds must be a whole number 0-600")

    def resolved_gh_config_dir(self, home: Path) -> Path:
        """`gh_config_dir` against `home`, with `..` and every symlink resolved."""
        declared = self.gh_config_dir
        path = home / declared[2:] if declared.startswith("~/") else Path(declared)
        return Path(os.path.realpath(path))

    def shares_operator_gh_dir(self, home: Path, environ: Mapping[str, str]) -> bool:
        """Whether `gh_config_dir` IS gh's own default directory, however it is spelled.

        gh's default is `$XDG_CONFIG_HOME/gh` when that is set, else `~/.config/gh`. Both are
        refused, since an operator with XDG set may still keep a login in the other. The
        comparison is between resolved paths, so an absolute spelling, a `..` or a symlink
        cannot route the runner onto the operator's keyring-backed login.
        """
        defaults = [home / ".config" / "gh"]
        if environ.get("XDG_CONFIG_HOME"):
            defaults.append(Path(environ["XDG_CONFIG_HOME"]) / "gh")
        mine = self.resolved_gh_config_dir(home)
        return any(Path(os.path.realpath(default)) == mine for default in defaults)

    def registration(self, platform: PlatformConfig) -> tuple[str, str, str]:
        """`(owner/name, registration URL, problem)`; the problem is empty when resolvable."""
        if platform.kind != ForgeKind.GITHUB.value:
            kind = platform.kind
            return (
                "",
                "",
                f"the sovereign runner is a GitHub Actions runner; [platform] kind is {kind}",
            )
        slug = self.repository or platform.repository
        if not slug:
            return (
                "",
                "",
                "runners.repository is empty and [platform] names no repository to derive it from",
            )
        return slug, f"https://{platform.host or 'github.com'}/{slug}", ""


DEFAULT_APPROVAL_FORBIDDEN: tuple[str, ...] = (
    "src/vibey_tools/gh/docs/**",
    ".vibey-gh.toml",
    ".claude/settings.json",
    ".github/**",
    "CODEOWNERS",
)
# The one entry an `unattended_approval.authors` list may carry instead of naming every
# maintainer a second time. It expands from `.github/CODEOWNERS`, which already records who
# may approve a change to an owned path, so the two lists cannot drift apart by one of them
# being edited alone and nobody noticing.
CODEOWNERS_SENTINEL = "@codeowners"


@dataclass(frozen=True)
class ApprovalTierConfig:
    """One rung of a lane's path hierarchy: the paths it covers and what it demands.

    A tier is how a lane says "this kind of path needs this much". The demands are only ever
    additions to the grant (12.f): they can make a pull request harder to approve, never
    easier, and `forbidden_paths` stays the floor beneath every tier.
    """

    name: str
    # Globs over the changed paths, matched the way `forbidden_paths` is.
    paths: tuple[str, ...]
    # The most files a pull request may change in this tier. 0 means no limit, which a tier
    # must say on purpose: a limit left out is a decision taken for the next adopter.
    max_files: int = 0
    # When the tier is touched, at least one changed path in the pull request (anywhere) must
    # match one of these globs: code does not land without a test beside it. Empty asks for none.
    paired_tests: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("an approval tier needs a name")
        if not self.paths:
            raise ValueError(f"approval tier {self.name!r} must name paths")
        _unique_nonempty(f"approval tier {self.name!r} paths", self.paths)
        _unique_nonempty(f"approval tier {self.name!r} paired_tests", self.paired_tests)
        if isinstance(self.max_files, bool) or not isinstance(self.max_files, int):
            raise TypeError(f"approval tier {self.name!r} max_files must be a whole number")
        if self.max_files < 0:
            raise ValueError(f"approval tier {self.name!r} max_files must not be negative")


@dataclass(frozen=True)
class ApprovalLaneConfig:
    """One automation lane whose pull requests a delegated approver may vouch for (12.f).

    The general grant approves a READY pull request by an admitted author. A lane is how the
    operator also admits a DRAFT that an automated run opened, and only inside a bound the
    lane declares: the head branch it opens, and a hierarchy of path tiers. Each changed file
    belongs to the FIRST tier whose paths match it, so tiers are declared most sensitive
    first, and a file in no tier refuses the whole pull request. Every tier a pull request
    touches applies its own demands. A lane never replaces a gate: author, forbidden paths,
    green gates and the approving account's independence are all still required.

    Defaults refuse: a lane with no tiers admits nothing and is rejected.
    """

    name: str
    # Glob over the pull request's head branch. A lane's pull requests are the ones it names.
    branch: str
    tiers: tuple[ApprovalTierConfig, ...]
    # Whether the approver may approve a draft that matches this lane. False keeps the lane a
    # pure path bound on pull requests the general grant already reaches.
    accept_draft: bool = False

    def __post_init__(self) -> None:
        if not self.name or not self.branch:
            raise ValueError("an approval lane needs a name and a branch glob")
        if not self.tiers:
            raise ValueError(
                f"unattended_approval lane {self.name!r} must declare tiers -- a lane that "
                "bounds nothing would admit everything"
            )
        if not isinstance(self.accept_draft, bool):
            raise TypeError(f"lane {self.name!r} accept_draft must be true or false")


@dataclass(frozen=True)
class UnattendedApprovalConfig:
    """The operator's grant to a delegated approver (sub-doctrine 12.f, ADR-0049).

    12.f puts the judgement here rather than in the approver: an operator fixes what may be
    approved and what never may, once, and the approver applies a standard it did not choose
    and cannot alter. This dataclass is that standard as the repository declares it -- the
    DECLARED half of the grant (12.c). The live half is the repository variable
    `switch_variable` names (`VIBEY_UNATTENDED_APPROVAL` by default), whose value is
    deliberately not here: withdrawal must need no merge. `live_switch_required` decides
    whether that variable must also say "on", or only has the power to withdraw. `vibey-gh approve-check`
    (`vibey.infrastructure.gh.approval_check`) is what reads both halves.

    Defaults refuse. `enabled` is False and `branches` and `authors` are empty, so a
    repository that has merely upgraded vibey-gh has granted nothing -- absence of a grant is
    refusal, never permission, and a default that approved anything would make the upgrade
    itself a grant.
    """

    enabled: bool = False
    # Branch globs a delegated approver may act on. Empty means none, which is why
    # `enabled = true` with no branches is rejected below rather than silently doing nothing.
    branches: tuple[str, ...] = ()
    # Forge logins whose pull requests a delegated approver may act on. `branches` bounds
    # WHERE a change may land; this bounds WHOSE change may be approved there, and the two
    # are not the same bound -- a lane glob says nothing about who pushed to it. An entry may
    # be `CODEOWNERS_SENTINEL`, expanded by `expand_authors` below. Empty means nobody, which
    # is why `enabled = true` with no authors is rejected rather than quietly meaning anyone.
    authors: tuple[str, ...] = ()
    # Paths that no delegated approval may ever touch. A change touching one is refused
    # WHOLE: an approver does not approve the safe subset of a pull request.
    forbidden_paths: tuple[str, ...] = DEFAULT_APPROVAL_FORBIDDEN
    # A delegated approval is added to the deterministic gates and never substituted for one.
    # Configurable because an adopter may gate differently, but off is a decision to state,
    # not a default to inherit.
    require_all_gates: bool = True
    # The LIVE half of the grant: the repository variable `vibey-gh approve-check` reads on
    # every check, and the exact value it must hold. The variable's VALUE is deliberately not
    # a key -- withdrawal must need no merge -- but which variable, and what "on" is spelled
    # as, are facts about the repository and are declared here rather than compiled in
    # (12.h). Anything but exactly `switch_value`, including a variable nobody can read, is
    # refusal.
    switch_variable: str = "VIBEY_UNATTENDED_APPROVAL"
    switch_value: str = "on"
    # Which half turns the grant on. True (the default, refusing): the variable must read
    # exactly `switch_value`, so granting takes both a reviewed merge and a variable. False:
    # `enabled = true` here grants, reviewed in the pull request that set it (12.f: "granting
    # is deliberate, declared and reviewed"), and the variable becomes withdrawal only --
    # unset or `switch_value` leaves the grant standing, anything else withdraws it at once,
    # with no merge (12.f: "withdrawal is immediate and unilateral"). Unreadable still refuses.
    live_switch_required: bool = True
    # Lanes an approver may also vouch for (see `ApprovalLaneConfig`). Empty is the old grant.
    lanes: tuple[ApprovalLaneConfig, ...] = ()

    def __post_init__(self) -> None:
        # The switch is validated whether or not the grant is on: a switch that could never
        # be set is wrong the day somebody turns the grant on, and that is the worst day to
        # find out. Everything below the early return binds only an enabled grant.
        if not SECRET_NAME_PATTERN.fullmatch(self.switch_variable):
            raise ValueError(
                "unattended_approval.switch_variable must be a repository variable name "
                "(letters, digits and underscores, not starting with a digit) -- a switch "
                "nobody can set is a grant nobody can withdraw"
            )
        if not self.switch_value or self.switch_value != self.switch_value.strip():
            raise ValueError(
                "unattended_approval.switch_value must be non-empty with no surrounding "
                "whitespace -- it is compared exactly, and whitespace nobody can see is a "
                "value nobody can match"
            )
        # Exactly a bool: this key decides whether a second, live consent is needed, and a
        # value that merely reads false (0, "", an empty list) must not quietly drop it.
        if not isinstance(self.live_switch_required, bool):
            raise TypeError(
                "unattended_approval.live_switch_required must be true or false -- it decides "
                "whether the repository variable must also say the grant is on"
            )
        if not self.enabled:
            return
        _unique_nonempty("unattended_approval.branches", self.branches)
        _unique_nonempty("unattended_approval.authors", self.authors)
        _unique_nonempty("unattended_approval.forbidden_paths", self.forbidden_paths)
        if not self.branches:
            raise ValueError(
                "unattended_approval.branches must not be empty when enabled -- "
                "an approver with no branch to act on is a grant that says nothing"
            )
        if not self.authors:
            raise ValueError(
                "unattended_approval.authors must not be empty when enabled -- "
                "a grant that names nobody authorises nobody, and the absence of a grant "
                "is refusal and never permission (12.f)"
            )
        if not self.forbidden_paths:
            raise ValueError(
                "unattended_approval.forbidden_paths must not be empty when enabled -- "
                "it is the bound, and a grant with no bound is not a grant"
            )
        if ".vibey-gh.toml" not in self.forbidden_paths:
            raise ValueError(
                "unattended_approval.forbidden_paths must contain '.vibey-gh.toml' -- "
                "12.f: an approver may never approve a change to its own grant"
            )


def expand_authors(authors: tuple[str, ...], root: Path) -> tuple[str, ...]:
    """Resolve `@codeowners` in an author allowlist to the logins CODEOWNERS names.

    A tuple without the sentinel comes back unchanged, so a repository that spells its
    maintainers out pays nothing for this. Where the sentinel is present, it is replaced in
    place by every distinct owner `.github/CODEOWNERS` names, order preserved and duplicates
    dropped -- so a list that both spells a login out and inherits it through the sentinel
    yields that login once, where it first appeared.

    The leading `@` is stripped from each owner because CODEOWNERS writes a login the way a
    mention does and a forge reports an author the way an account is named:
    `adammatthewsteinberger`, never `@adammatthewsteinberger`. Comparing the two spellings
    would match nobody while looking like a populated allowlist.

    This is a module-level function rather than a method because it reads the filesystem and
    `UnattendedApprovalConfig` is the declared grant -- a frozen value that validates itself
    and touches no disk. Expansion is a separate act, performed where a root is in hand.
    """
    if CODEOWNERS_SENTINEL not in authors:
        return authors
    # A repository with no CODEOWNERS expands the sentinel to NOTHING rather than raising.
    # That is defensible only because it fails CLOSED, and so does the neighbouring case of a
    # CODEOWNERS that names nobody: both leave the allowlist empty, and an empty allowlist
    # authorises nobody -- never everybody. `__post_init__` refuses an enabled grant with no
    # authors, so a silent expansion to nothing can never become a silent widening.
    codeowners = root / ".github" / "CODEOWNERS"
    owners: list[str] = []
    if codeowners.is_file():
        for line in codeowners.read_text(encoding="utf-8").splitlines():
            # An owner is a whitespace-delimited token beginning with `@`. Matching the token
            # rather than the `@` itself is what keeps the domain of an email owner -- which
            # CODEOWNERS also permits -- out of a list that is compared against forge logins.
            owners.extend(
                token[1:]
                for token in line.partition("#")[0].split()
                if token.startswith("@") and len(token) > 1
            )
    expanded: list[str] = []
    for entry in authors:
        for login in owners if entry == CODEOWNERS_SENTINEL else [entry]:
            if login not in expanded:
                expanded.append(login)
    return tuple(expanded)


@dataclass(frozen=True)
class PrAutomationSovereignRepairConfig:
    """Whether a failing review is corrected by an open-weights model, and how (#1400).

    With `enabled`, a review whose findings make it fail is handed, findings and all, to
    gptossloop on a GitHub-hosted runner with a declared open-weights model. The patch it
    writes is published to the pull request's branch by the same guarded step the paid
    repair uses, CI and the exact-head review run again on the new head, and the bounded
    `max_repair_attempts` budget is spent one attempt per patch. A repair that produces no
    patch, or a budget that is spent, hands the pull request to a person by label.

    Off by default: a local model's finding can be wrong (the large-diff study measured
    11-56% false positives per part), so letting one start an edit is a decision the
    repository declares aloud. No paid counterparty is reached on this path (8.a).
    """

    enabled: bool = False
    # A GitHub-hosted runner label: the model runs on the runner's CPU, so a repair never
    # contends with live reviews for the self-hosted model slot.
    runs_on: str = "ubuntu-24.04-arm"
    # Ollama models, tried in order until one can be pulled.
    models: tuple[str, ...] = ("gpt-oss:20b",)
    max_turns: int = 30
    # The agent step's limit. A hosted job stops at 360 minutes; this leaves room to set
    # up and to hand the patch over.
    timeout_minutes: int = 150

    def __post_init__(self) -> None:
        if not isinstance(self.enabled, bool):
            raise ValueError(  # noqa: TRY004
                f"pr_automation.sovereign_repair.enabled must be true or false, not {self.enabled!r}"
            )
        if not isinstance(self.runs_on, str) or not _RUNNER_LABEL_RE.fullmatch(self.runs_on):
            raise ValueError(
                "pr_automation.sovereign_repair.runs_on must be one runner label of letters,"
                f" digits, '.', '_' or '-': {self.runs_on!r}"
            )
        if not self.models:
            raise ValueError("pr_automation.sovereign_repair.models must name at least one model")
        for model in self.models:
            if not isinstance(model, str) or not _OLLAMA_MODEL_RE.fullmatch(model):
                raise ValueError(
                    f"pr_automation.sovereign_repair.models entry is not an Ollama model: {model!r}"
                )
        if len(set(self.models)) != len(self.models):
            raise ValueError("pr_automation.sovereign_repair.models must not repeat a model")
        if type(self.max_turns) is not int or not 1 <= self.max_turns <= 200:
            raise ValueError(
                "pr_automation.sovereign_repair.max_turns must be a whole number from 1 to 200"
            )
        if type(self.timeout_minutes) is not int or not 10 <= self.timeout_minutes <= 330:
            raise ValueError(
                "pr_automation.sovereign_repair.timeout_minutes must be a whole number from 10 to 330"
            )

    @classmethod
    def from_table(cls, table: Mapping[str, object]) -> PrAutomationSovereignRepairConfig:
        """The configuration `[pr_automation.sovereign_repair]` declares, every key it leaves
        out at its default. A key this table does not know is refused, never ignored."""
        known = {field.name for field in dataclasses.fields(cls)}
        unknown = sorted(set(table) - known)
        if unknown:
            raise ValueError(f"pr_automation.sovereign_repair does not know {', '.join(unknown)}")
        values = dict(table)
        models = values.get("models")
        if isinstance(models, list):
            values["models"] = tuple(models)
        return cls(**values)  # type: ignore[arg-type]


@dataclass(frozen=True)
class PrAfConfig:
    """Agent-Field `pr-af` as the repository's declared exact-head reviewer.

    pr-af is a third-party reviewer that runs as an AgentField node in Docker Compose and
    reaches a model through OpenRouter -- a paid counterparty, so sub-doctrine 8.b makes it
    declared-only and `enabled` is false for every adopter that says nothing. This
    repository declares it on (`.vibey-gh.toml`), with the sovereign lane still running
    beside it as the second opinion.

    The venue chooses the model, which is how cost and independence are balanced: a hosted
    runner cannot reach the operator's machine, so it reviews through OpenRouter, while the
    operator's own runner (`host_enabled`) may review on a model it serves itself
    (`host_provider = "local"`), which costs nothing. `hosted_enabled = false` drops the
    paid venue entirely, so a repository can run on its own hardware and never hold an
    OpenRouter key.

    `ref` is a full commit SHA, never a branch: the review job checks third-party code out
    with a token that can write the pull request. A branch would let that code change
    between runs without a diff in this repository. Updating the reviewer is therefore a
    commit here, reviewed like any other dependency bump.

    The job runs on a GitHub-hosted runner by default. `host_enabled` offers the operator's
    own runner instead -- but only while its heartbeat is fresh, so a sleeping laptop
    cannot queue a pull request forever -- and the hosted job runs whenever the host is not
    ready. The hosted job remains the default venue.
    """

    enabled: bool = False
    # Whether the gate follows pr-af's verdict instead of the sovereign/paid fallback. True
    # only matters while `enabled`; with no pr-af verdict the fallback decides either way.
    default: bool = True
    # `owner/name`, as `actions/checkout` spells a repository.
    repository: str = "Agent-Field/pr-af"
    # A full 40-character commit SHA. Empty until a repository declares one.
    ref: str = ""
    runs_on: str = "ubuntu-latest"
    # Prefer the operator's own runner when its heartbeat is fresh. Off by default: the
    # hosted venue needs no machine to be awake. The host venue is the sovereign lane's
    # runner -- its label and heartbeat are `[pr_automation.fallback]`'s -- so the readiness
    # probe is evidence about the machine the job will actually land on.
    host_enabled: bool = False
    model: str = "deepseek/deepseek-v4-flash-0731"
    # Whether the GitHub-hosted venue exists. True by default -- it is what makes the gate
    # dependable when the operator's machine sleeps. False drops the paid venue: with the
    # host not ready, pr-af gives no verdict and the fallback decides.
    hosted_enabled: bool = True
    # Which model the HOST venue reviews on: "openrouter" (the paid model above, the
    # default) or "local" (a model the operator serves, at no cost). The hosted venue is
    # always OpenRouter, because a hosted runner cannot reach the operator's machine.
    host_provider: str = "openrouter"
    # The local model id and server. Empty means the sovereign lane's own
    # (`[pr_automation.fallback]` model and base_url), so one declaration serves both.
    local_model: str = ""
    local_base_url: str = ""
    # Whether a local model's "nothing blocking" may pass the gate by itself. FALSE by
    # default, because a smaller model's approval is the unsafe direction: its block is
    # authoritative (fail closed), but a pass leaves the sovereign/paid fallback to decide,
    # exactly as if pr-af had produced no verdict. Turn it on once its reviews have earned it.
    local_verdict_passes: bool = False
    depth: str = "standard"
    # The review's own caps, passed to pr-af's input. A review that reaches either cap is
    # not a verdict: the gate falls back rather than treating a partial pass as a pass.
    max_cost_usd: float = 2.0
    max_duration_seconds: int = 3600
    # The workflow job's limit: build, review and teardown. A hosted job stops at 360.
    timeout_minutes: int = 120
    # The repository secret holding the OpenRouter key, named rather than carried.
    openrouter_secret: str = "OPENROUTER_API_KEY"

    _DEPTHS = ("auto", "quick", "standard", "deep")
    _HOST_PROVIDERS = ("openrouter", "local")

    @property
    def needs_openrouter(self) -> bool:
        """Whether any scheduled venue reads the router secret.

        A repository that reviews only on its own hardware, with a local model, never holds
        an OpenRouter key at all.
        """
        return self.hosted_enabled or (self.host_enabled and self.host_provider == "openrouter")

    def __post_init__(self) -> None:
        for key in ("enabled", "default", "host_enabled", "hosted_enabled", "local_verdict_passes"):
            value = getattr(self, key)
            if not isinstance(value, bool):
                raise ValueError(  # noqa: TRY004
                    f"pr_automation.pr_af.{key} must be true or false, not {value!r}"
                )
        if not self.enabled:
            return
        if self.host_provider not in self._HOST_PROVIDERS:
            raise ValueError(
                "pr_automation.pr_af.host_provider must be one of "
                f"{', '.join(self._HOST_PROVIDERS)}: {self.host_provider!r}"
            )
        if not (self.hosted_enabled or self.host_enabled):
            raise ValueError(
                "pr_automation.pr_af needs at least one venue: hosted_enabled or host_enabled"
            )
        if self.host_provider == "local" and not self.host_enabled:
            raise ValueError(
                'pr_automation.pr_af.host_provider = "local" needs host_enabled = true: a '
                "local model is served by the operator's own runner, never a hosted one"
            )
        if self.local_model and not _PR_AF_MODEL_RE.fullmatch(self.local_model):
            raise ValueError(
                f"pr_automation.pr_af.local_model is not a model id: {self.local_model!r}"
            )
        if self.local_base_url:
            parts = urlsplit(self.local_base_url)
            if parts.scheme not in ("http", "https") or not parts.hostname:
                raise ValueError(
                    "pr_automation.pr_af.local_base_url must be an http(s) address: "
                    f"{self.local_base_url!r}"
                )
        if not _RUNNER_SLUG_RE.fullmatch(self.repository):
            raise ValueError(
                f"pr_automation.pr_af.repository must be an owner/name: {self.repository!r}"
            )
        if not _PR_AF_COMMIT_RE.fullmatch(self.ref):
            raise ValueError(
                "pr_automation.pr_af.ref must be a full 40-character commit SHA, never a "
                f"branch: {self.ref!r}"
            )
        if not _RUNNER_LABEL_RE.fullmatch(self.runs_on):
            raise ValueError(
                "pr_automation.pr_af.runs_on must be one GitHub-hosted runner label: "
                f"{self.runs_on!r}"
            )
        if not _PR_AF_MODEL_RE.fullmatch(self.model):
            raise ValueError(f"pr_automation.pr_af.model is not a model id: {self.model!r}")
        if self.depth not in self._DEPTHS:
            raise ValueError(
                f"pr_automation.pr_af.depth must be one of {', '.join(self._DEPTHS)}: {self.depth!r}"
            )
        if not _real(self.max_cost_usd) or not 0 < self.max_cost_usd <= 100:
            raise ValueError("pr_automation.pr_af.max_cost_usd must be above 0, at most 100")
        if (
            type(self.max_duration_seconds) is not int
            or not 60 <= self.max_duration_seconds <= 21600
        ):
            raise ValueError(
                "pr_automation.pr_af.max_duration_seconds must be a whole number from 60 to 21600"
            )
        if type(self.timeout_minutes) is not int or not 10 <= self.timeout_minutes <= 350:
            raise ValueError(
                "pr_automation.pr_af.timeout_minutes must be a whole number from 10 to 350"
            )
        if self.max_duration_seconds + 900 > self.timeout_minutes * 60:
            raise ValueError(
                "pr_automation.pr_af.timeout_minutes must leave at least 15 minutes beyond "
                "max_duration_seconds for the compose build, startup and teardown"
            )
        if not SECRET_NAME_PATTERN.fullmatch(self.openrouter_secret):
            raise ValueError(
                "pr_automation.pr_af.openrouter_secret must be a secret name: "
                f"{self.openrouter_secret!r}"
            )

    @classmethod
    def from_table(cls, table: Mapping[str, object]) -> PrAfConfig:
        """The configuration `[pr_automation.pr_af]` declares, every key it leaves out at
        its default. A key this table does not know is refused, never ignored."""
        known = {field.name for field in dataclasses.fields(cls)}
        unknown = sorted(set(table) - known)
        if unknown:
            raise ValueError(f"pr_automation.pr_af does not know {', '.join(unknown)}")
        return cls(**table)  # type: ignore[arg-type]


@dataclass(frozen=True)
class PrAutomationConfig:
    enabled: bool = True
    scan_workflows: tuple[str, ...] = DEFAULT_SCAN_WORKFLOWS
    ignored_checks: tuple[str, ...] = DEFAULT_IGNORED_CHECKS
    max_repair_attempts: int = 3
    model: str = "claude-sonnet-5"
    review_untrusted_authors: bool = True
    repair_untrusted_authors: bool = True
    replace_fork_prs: bool = True
    retain_schedule_backstop: bool = True
    # Claude Code plugin marketplaces and plugins the review, repair, and conflict jobs
    # load. Empty by default: the marketplace these templates once hard-coded
    # (github.com/the-vibey-project/vibey-skills) no longer exists, and a marketplace
    # that cannot be cloned fails the review outright rather than reviewing without it.
    # An entry is an https Git URL, or a path relative to the repository root, which is
    # read from the trusted checkout of the default branch -- never from the pull
    # request's own tree, so a contributor cannot choose the plugins that review them.
    plugin_marketplaces: tuple[str, ...] = ()
    plugins: tuple[str, ...] = ()
    # Whether `conventional-commits.yml` REWRITES a nonconforming subject, or only
    # reports it. True by default because that is what the workflow has always done and
    # ADR-0018 forbids quietly taking a working capability away from an adopter.
    #
    # The trade a repository is choosing here is real: normalisation produces
    # `chore: <the original subject>`, which conforms without choosing a meaningful type,
    # so a bug fix normalised this way is filed as a chore -- and in a repository whose
    # changelog sections are derived from the type, that is a wrong label rather than a
    # missing one. Set it false where the author should pick the type themselves; the
    # check still runs and still fails, just without rewriting anybody's history.
    normalise_commit_subjects: bool = True
    # The declaration sub-doctrine 8.b asks for before a paid counterparty is reached: may
    # the exact-head review call the paid model (`anthropics/claude-code-action`, holding
    # `[ai] auth_secret`)? FALSE by default, because 8.b makes paid declared-only --
    # undeclared means sovereign only. False, the sovereign lane answers the WHOLE review
    # (both halves of `vibey.infrastructure.gh.review_contract`) for a trusted author whose head is in
    # this repository, the paid `review` job never runs, and every other pull request --
    # an outside author, a fork, or one arriving while the sovereign runner is down -- is
    # told plainly that it needs a human review. True keeps the two-lane review exactly as
    # it was: the sovereign lane carries the diff half for a trusted author and the paid
    # reviewer the rest, or the whole review for anyone else.
    #
    # One key per paid use, like `review_untrusted_authors` / `repair_untrusted_authors`
    # beside it: whether the review may be paid is a different question from whether an
    # agent may edit the branch, and a repository may well answer them differently.
    paid_review: bool = False
    # May the repair job hand failing scans (or the paid review's findings) to the paid
    # model to edit the branch? False by default (8.b). Undeclared, the job is never
    # scheduled and the gate says a human is needed for the failing scans.
    paid_repair: bool = False
    # May the conflict-resolution job hand a merge conflict to the paid model? False by
    # default (8.b). Undeclared, the job is never scheduled and the run says a human is
    # needed to resolve the conflict.
    paid_conflict_resolution: bool = False
    observability: PrAutomationObservabilityConfig = PrAutomationObservabilityConfig()
    fallback: PrAutomationFallbackConfig = PrAutomationFallbackConfig()
    sovereign_repair: PrAutomationSovereignRepairConfig = PrAutomationSovereignRepairConfig()
    review_canary: ReviewCanaryConfig = ReviewCanaryConfig()
    pr_af: PrAfConfig = PrAfConfig()

    def __post_init__(self) -> None:
        for key in ("paid_review", "paid_repair", "paid_conflict_resolution"):
            value = getattr(self, key)
            if not isinstance(value, bool):
                # A declaration is a human writing `true`. A string or a number read as
                # truthy would reach for a paid counterparty on a typo. ValueError, like
                # every other refusal of a configuration value here: callers handle one.
                raise ValueError(  # noqa: TRY004
                    f"pr_automation.{key} must be true or false, not {value!r}"
                )
        _unique_nonempty("pr_automation.scan_workflows", self.scan_workflows)
        _unique_nonempty("pr_automation.ignored_checks", self.ignored_checks)
        _unique_nonempty("pr_automation.plugin_marketplaces", self.plugin_marketplaces)
        _unique_nonempty("pr_automation.plugins", self.plugins)
        for entry in self.plugin_marketplaces:
            if entry.startswith("https://"):
                if any(char.isspace() for char in entry):
                    raise ValueError(
                        f"pr_automation.plugin_marketplaces URL contains whitespace: {entry!r}"
                    )
            elif (
                entry.startswith(("/", "~"))
                or "://" in entry
                or ".." in Path(entry).parts
                or any(char.isspace() for char in entry)
            ):
                raise ValueError(
                    "pr_automation.plugin_marketplaces entries must be an https Git URL or a"
                    f" repository-relative path without '..': {entry!r}"
                )
        for plugin in self.plugins:
            name, at, marketplace = plugin.partition("@")
            if not (name and at and marketplace) or any(char.isspace() for char in plugin):
                raise ValueError(
                    f"pr_automation.plugins entries must be '<plugin>@<marketplace>': {plugin!r}"
                )
        if self.plugins and not self.plugin_marketplaces:
            raise ValueError("pr_automation.plugins needs at least one plugin_marketplaces entry")
        if self.enabled and not self.scan_workflows:
            raise ValueError("pr_automation.scan_workflows must not be empty when enabled")
        if not 1 <= self.max_repair_attempts <= 10:
            raise ValueError("pr_automation.max_repair_attempts must be between 1 and 10")
        if not self.model.strip():
            raise ValueError("pr_automation.model must not be empty")


def _merge_queue(section: TomlTable, default_merge_method: str) -> MergeQueueConfig:
    """The declared queue for one branch, defaulting to that branch's own merge style.

    The default is passed in rather than fixed here because the two permanent branches do
    not merge the same way: feature pull requests squash into the integration branch and
    the release branch takes a rebase, so one constant would be wrong for one of them.
    """
    defaults = MergeQueueConfig(merge_method=default_merge_method)
    return MergeQueueConfig(
        enabled=section.get("enabled", defaults.enabled),
        merge_method=section.get("merge_method", defaults.merge_method),
        grouping_strategy=section.get("grouping_strategy", defaults.grouping_strategy),
        check_response_timeout_minutes=section.get(
            "check_response_timeout_minutes", defaults.check_response_timeout_minutes
        ),
        max_entries_to_build=section.get("max_entries_to_build", defaults.max_entries_to_build),
        max_entries_to_merge=section.get("max_entries_to_merge", defaults.max_entries_to_merge),
        min_entries_to_merge=section.get("min_entries_to_merge", defaults.min_entries_to_merge),
        min_entries_to_merge_wait_minutes=section.get(
            "min_entries_to_merge_wait_minutes", defaults.min_entries_to_merge_wait_minutes
        ),
    )


def _ruleset(
    section: TomlTable,
    default_checks: tuple[str, ...],
    default_approvals: int,
    default_merge_method: str = "SQUASH",
) -> RulesetConfig:
    return RulesetConfig(
        merge_queue=_merge_queue(section.get("merge_queue", {}), default_merge_method),
        required_checks=tuple(section.get("required_checks", default_checks)),
        strict_required_checks=section.get("strict_required_checks", True),
        required_approvals=section.get("required_approvals", default_approvals),
        dismiss_stale_reviews=section.get("dismiss_stale_reviews", True),
        require_code_owner_review=section.get("require_code_owner_review", False),
        require_conversation_resolution=section.get("require_conversation_resolution", True),
        require_linear_history=section.get("require_linear_history", True),
        require_signed_commits=section.get("require_signed_commits", False),
        allow_force_pushes=section.get("allow_force_pushes", False),
        allow_deletions=section.get("allow_deletions", False),
        bypass_actors=tuple(section.get("bypass_actors", DEFAULT_RULESET_BYPASS_ACTORS)),
        allowed_merge_methods=tuple(section.get("allowed_merge_methods", ())),
        minimum_coverage=section.get("minimum_coverage"),
        max_coverage_drop=section.get("max_coverage_drop"),
        absent_rules=_rule_types(section.get("absent_rules", ())),
    )


def _rule_types(raw: object) -> tuple[str, ...]:
    """A list of rule type names from TOML. A bare string is refused: `tuple("creation")`
    would silently become eight one-letter rule types."""
    if not isinstance(raw, list | tuple):
        raise TypeError(f"rulesets.absent_rules must be a list of rule types, got {raw!r}")
    return tuple(raw)


@dataclass(frozen=True)
class IssueAutomationConfig:
    """Policy for autonomously proposing a solution to a published issue.

    Issue text is contributor-controlled, so the defaults are deliberately closed for
    anyone outside the trusted set: an outside issue is solved only after a maintainer
    applies `required_label`. Everything a consuming repository could reasonably want to
    change — the model, the budget, the branch namespace, the base branch, which labels
    opt in or out, and whether a pull request is opened at all — is configuration rather
    than a code change, because this ships to repositories the author never sees.
    """

    enabled: bool = True
    model: str = "claude-sonnet-5"
    max_attempts: int = 2
    max_turns: int = 200
    branch_prefix: str = "vibey-gh/issue"
    base_branch: str = ""
    solve_untrusted_authors: bool = False
    required_label: str = SOLVE_LABEL
    trigger_labels: tuple[str, ...] = ()
    ignored_labels: tuple[str, ...] = DEFAULT_IGNORED_ISSUE_LABELS
    open_pull_request: bool = True
    draft_pull_request: bool = True
    retain_schedule_backstop: bool = True
    # Post a bounded local-model triage comment when the paid solve produced nothing —
    # the issue path's counterpart to [pr_automation.fallback], sharing its runner, model
    # and limits. On by default per sub-doctrine 8.a (#277): the sovereign path is the
    # preference, not the opt-in. A repository with no runner loses nothing, because the
    # job is scheduled only while the sovereign heartbeat is fresh, not on this flag alone.
    fallback_enabled: bool = True

    def __post_init__(self) -> None:
        _unique_nonempty("issue_automation.trigger_labels", self.trigger_labels)
        _unique_nonempty("issue_automation.ignored_labels", self.ignored_labels)
        if not 1 <= self.max_attempts <= 10:
            raise ValueError("issue_automation.max_attempts must be between 1 and 10")
        if not 1 <= self.max_turns <= 1000:
            raise ValueError("issue_automation.max_turns must be between 1 and 1000")
        if not self.model.strip():
            raise ValueError("issue_automation.model must not be empty")
        prefix = self.branch_prefix
        if not prefix.strip() or any(char.isspace() for char in prefix):
            raise ValueError("issue_automation.branch_prefix must be non-empty and unspaced")
        if prefix.startswith(("-", "/")) or prefix.endswith("/") or ":" in prefix or ".." in prefix:
            raise ValueError(f"issue_automation.branch_prefix is unsafe: {prefix!r}")
        if any(char.isspace() for char in self.required_label):
            raise ValueError("issue_automation.required_label must contain no whitespace")


@dataclass(frozen=True)
class AiConfig:
    """Where the AI steps send their requests, and which secret authorises them.

    Every AI step runs Claude Code, which honours `ANTHROPIC_BASE_URL`. Pointing that at a
    gateway serving the Anthropic Messages API — LiteLLM and friends translate it to
    Gemini, Qwen, a local model, anything — is the whole of what it takes to run this
    automation somewhere other than Anthropic. The alternative, teaching five workflows
    about a second vendor's request shape, buys nothing the gateway does not.

    Nothing here changes behaviour until `base_url` is set: empty means the default
    endpoint, exactly as before this existed.

    `auth_secret` names a repository secret rather than carrying a token, because a
    configuration file is committed and a token must never be. Both header conventions are
    populated from it when a gateway is in use — Claude Code sends `x-api-key`, while some
    gateways read `Authorization` — so one secret works either way.
    """

    base_url: str = ""
    auth_secret: str = "ANTHROPIC_API_KEY"
    # How `auth_secret` authorises the claude-code-action step: "api_key" (the default, the
    # `anthropic_api_key` input, billed per token) or "oauth" (the `claude_code_oauth_token`
    # input, a subscription token from `claude setup-token`; ADR-0107's subscription-first
    # default). A gateway authenticates with the secret as a bearer token, so it has no oauth.
    auth: str = "api_key"

    def __post_init__(self) -> None:
        if not SECRET_NAME_PATTERN.match(self.auth_secret):
            raise ValueError(f"ai.auth_secret is not a valid secret name: {self.auth_secret!r}")
        if self.auth not in ("api_key", "oauth"):
            raise ValueError(f"ai.auth must be 'api_key' or 'oauth', not {self.auth!r}")
        if self.auth == "oauth" and self.base_url:
            raise ValueError("ai.auth = 'oauth' cannot be combined with ai.base_url (a gateway)")
        if self.base_url:
            if not self.base_url.startswith(("http://", "https://")):
                raise ValueError(f"ai.base_url must be an http(s) URL: {self.base_url!r}")
            # It renders into a workflow as a YAML scalar; whitespace would either break
            # the document or smuggle a second key in beside it.
            if any(character.isspace() for character in self.base_url):
                raise ValueError("ai.base_url must contain no whitespace")


@dataclass(frozen=True)
class ConversationConfig:
    """Answering a mention in a comment, and how far that answer may reach.

    Comments are the least guarded input a repository has, so the defaults are closed:
    outside commenters get no response at all, because answering everyone is a spending
    decision rather than something to inherit. `ignore_actors` is the loop guard — the
    automation must never answer its own reply, which would run and bill forever.
    """

    enabled: bool = True
    trigger: str = "@vibey"
    # Handles that still address the automation, answered with a warning that names `trigger`.
    # `@vibey-gh` was the default before `@vibey`; an adopter whose people still type it keeps
    # working, and sets this empty to stop answering it.
    legacy_triggers: tuple[str, ...] = ("@vibey-gh",)
    model: str = "claude-sonnet-5"
    max_interactions: int = 10
    respond_to_untrusted: bool = False
    allow_changes: bool = True
    ignore_actors: tuple[str, ...] = ("vibey[bot]", "github-actions[bot]", "claude[bot]")

    def __post_init__(self) -> None:
        _unique_nonempty("conversation.ignore_actors", self.ignore_actors)
        if not self.trigger.strip() or any(char.isspace() for char in self.trigger):
            raise ValueError("conversation.trigger must be non-empty and contain no whitespace")
        _unique_nonempty("conversation.legacy_triggers", self.legacy_triggers)
        if any(any(char.isspace() for char in handle) for handle in self.legacy_triggers):
            raise ValueError("conversation.legacy_triggers must contain no whitespace")
        if self.trigger in self.legacy_triggers:
            raise ValueError("conversation.legacy_triggers must not repeat conversation.trigger")
        if not 1 <= self.max_interactions <= 100:
            raise ValueError("conversation.max_interactions must be between 1 and 100")
        if not self.model.strip():
            raise ValueError("conversation.model must not be empty")
        if self.enabled and not self.ignore_actors:
            raise ValueError(
                "conversation.ignore_actors must name the automation's own identities, "
                "or it will answer its own replies forever"
            )


@dataclass(frozen=True)
class BranchSyncConfig:
    """Keeping open topic branches current with the integration branch.

    A branch that sits behind eventually conflicts, and the longer it waits the worse the
    conflict — so syncing on every merge stops that accumulating. A contributor's branch
    is updated the way GitHub's own "Update branch" button does it, as a merge and never a
    rewrite, so nobody's history is rearranged underneath them.
    """

    enabled: bool = True
    update_contributor_branches: bool = True
    max_self_heals: int = 2

    def __post_init__(self) -> None:
        if not 0 <= self.max_self_heals <= 10:
            raise ValueError("branch_sync.max_self_heals must be between 0 and 10")


_WALL_CLOCK = re.compile(r"([01]\d|2[0-3]):([0-5]\d)")
_IANA_ZONE = re.compile(r"[A-Za-z0-9_+\-]+(/[A-Za-z0-9_+\-]+)*")


@dataclass(frozen=True)
class AutonomyConfig:
    """The operator's standing grant, declared in `[autonomy]` (ratified by the operator's
    merge of #1300, 2026-10-01).

    vibey-gh does not act on it: agents read it, through the pointer in CLAUDE.md, AGENTS.md
    and GEMINI.md, as the operator's instruction. It is declared here so that it is
    validated rather than merely tolerated -- `doctor` used to report the whole table as one
    "vibey-gh does not read" -- and so that a grant is never read without its bounds: a
    `standing_grant` with an empty `never` is refused, because a grant is read narrowly
    (12.d) and one that names no edge has none to read. The `never` list restates where the
    SD-01 floor meets the work; it does not move the floor.
    """

    standing_grant: bool = False
    operator_role: str = ""
    scope: tuple[str, ...] = ()
    never: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.standing_grant, bool):
            raise TypeError("autonomy.standing_grant must be true or false")
        if not isinstance(self.operator_role, str):
            raise TypeError("autonomy.operator_role must be a string")
        _unique_nonempty("autonomy.scope", self.scope)
        _unique_nonempty("autonomy.never", self.never)
        if self.standing_grant and not self.never:
            raise ValueError(
                "autonomy.never must name the grant's bounds when standing_grant is true"
            )


@dataclass(frozen=True)
class SabbathConfig:
    """Sub-doctrine 8.i, fitted to the machine it runs on (vibey ADR-0070).

    The window is sundown Friday to sundown Saturday wherever this host stands; see
    `vibey.infrastructure.gh.sabbath` for the formula and `vibey.infrastructure.gh.sabbath_location` for how the host is
    found. Nothing here names a place: coordinates are per host and never committed, so
    they live in `local_config` (a TOML file with `latitude` and `longitude`) or the
    `VIBEY_SABBATH_LATITUDE`/`VIBEY_SABBATH_LONGITUDE` environment.

    `enabled` defaults to true: 8.i has no exception, and turning it off is a declared
    act, never a missing key. An unresolvable host is not "not the Sabbath": the window
    falls back to `fallback_opens`/`fallback_closes` in the host's zone, and says so.
    """

    enabled: bool = True
    # The IANA zone the civil day is read in; empty reads the host's own zone.
    timezone: str = ""
    local_config: str = "~/.config/vibey/sabbath.toml"
    # An explicit override for a caller holding a LOCAL, never-committed file -- the
    # operator's own vibey.toml. A committed file names no place.
    latitude: float | None = None
    longitude: float | None = None
    # Widens every window toward rest, both edges. Never narrows one.
    offset_minutes: int = 0
    # Extra widening when the location is only a time zone's reference city.
    coarse_margin_minutes: int = 90
    fallback_opens: str = "14:00"
    fallback_closes: str = "23:00"
    # Ask CoreLocation (macOS) or GeoClue (Linux) when their helpers are installed.
    location_service: bool = True
    # At the first beat after the window closes, re-fire the held merge train and promotion.
    resume_dispatch: bool = True
    # Where lanes register "paused for the Sabbath, resume with X" (one JSON file each).
    lanes_dir: str = "~/.local/state/vibey/sabbath-lanes"

    def __post_init__(self) -> None:
        for key in ("fallback_opens", "fallback_closes"):
            if _WALL_CLOCK.fullmatch(getattr(self, key)) is None:
                raise ValueError(f"sabbath.{key} must be a 24-hour HH:MM wall clock")
        for key in ("offset_minutes", "coarse_margin_minutes"):
            if not 0 <= getattr(self, key) <= 240:
                raise ValueError(f"sabbath.{key} must be between 0 and 240")
        if self.timezone and _IANA_ZONE.fullmatch(self.timezone) is None:
            raise ValueError("sabbath.timezone must be an IANA zone name such as Europe/London")
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("sabbath.latitude and sabbath.longitude are set together")
        if self.latitude is not None and not -90 <= self.latitude <= 90:
            raise ValueError("sabbath.latitude must be between -90 and 90")
        if self.longitude is not None and not -180 <= self.longitude <= 180:
            raise ValueError("sabbath.longitude must be between -180 and 180")


@dataclass(frozen=True)
class RealignConfig:
    """What happens to open topic branches when realign rewrites the integration branch.

    Realign replaces commits with rewritten copies, which strands any branch cut from one
    of them. These keys decide how much the automation may do about that on its own —
    rewriting and deleting branches is exactly the kind of thing an adopting repository
    should be able to switch off without editing code.
    """

    reconcile_branches: bool = True
    automation_prefixes: tuple[str, ...] = ("vibey-gh/",)
    close_duplicates: bool = True
    delete_duplicate_branches: bool = True
    notify_contributor_branches: bool = True

    def __post_init__(self) -> None:
        _unique_nonempty("realign.automation_prefixes", self.automation_prefixes)
        if self.reconcile_branches and not self.automation_prefixes:
            raise ValueError("realign.automation_prefixes must not be empty when reconciling")
        if any(
            prefix.startswith(("-", "/")) or ":" in prefix or ".." in prefix
            for prefix in self.automation_prefixes
        ):
            raise ValueError("realign.automation_prefixes entries must be safe ref prefixes")


@dataclass(frozen=True)
class GithubReleaseConfig:
    """How a release-branch commit becomes an immutable tag and GitHub Release.

    Not every push to the release branch carries a new version — a docs-only or
    tooling-only promotion is expected and, per `version.content_paths`/`code_paths`,
    deliberately publishes nothing new. `require_new_version` decides what that means: by
    default such a push is a no-op, because a version already tagged elsewhere is the
    normal, frequent case, not an error. Set it when the adopting repository's release
    branch should carry a new version on every push, so a tag that would otherwise move
    silently reports as the mistake it actually is.
    """

    enabled: bool = True
    tag_prefix: str = "v"
    generate_notes: bool = True
    require_new_version: bool = False

    def __post_init__(self) -> None:
        if not self.tag_prefix or any(char.isspace() for char in self.tag_prefix):
            raise ValueError(
                "github_release.tag_prefix must be non-empty and contain no whitespace"
            )


# Discord's own ceiling on a message's `content`, and the reason `max_message_chars` may be
# set lower but never higher: a longer body is refused by the API, not truncated.
DISCORD_CONTENT_LIMIT = 2000

# Which Conventional Commit types land in which named group, in the order the groups are
# shown. A type named nowhere lands in `other_group`; a breaking change of ANY type lands in
# `breaking_group`, which always leads.
DEFAULT_ANNOUNCE_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Added", ("feat",)),
    ("Fixed", ("fix",)),
)

# The word a type prefix becomes on the announced line: `fix(paper): x` reads `Fix · paper: x`.
DEFAULT_ANNOUNCE_TYPE_WORDS: tuple[tuple[str, str], ...] = (
    ("feat", "Feature"),
    ("fix", "Fix"),
    ("docs", "Docs"),
    ("perf", "Performance"),
    ("refactor", "Refactor"),
    ("test", "Tests"),
    ("build", "Build"),
    ("ci", "CI"),
    ("chore", "Chore"),
    ("style", "Style"),
    ("revert", "Revert"),
)

# Subjects that are bookkeeping rather than change: hidden from the list, but COUNTED on the
# line after it, so a reader can see that something was left out and how much.
DEFAULT_ANNOUNCE_NOISE: tuple[str, ...] = (
    r"^Merge (pull request|branch|remote-tracking branch) ",
    r"^chore\(merge\)",
    r"^chore\(release\)",
    r"^chore\(heartbeat\)",
    r"^chore: (resolve merge conflicts|sync with |merge )",
)

_ANNOUNCE_TYPE = re.compile(r"^[a-z][a-z0-9-]*$")

# The keys of `[announce]` that are plain scalars, read as given; the three structured ones
# are frozen by `AnnounceConfig.from_table` itself.
_ANNOUNCE_SCALARS = (
    "enabled",
    "webhook_secret",
    "username",
    "max_changes",
    "max_subject_chars",
    "max_message_chars",
    "include_other",
    "breaking_group",
    "other_group",
    "link_pull_requests",
    "link_compare",
    "link_surfaces",
    "suppress_embeds",
    "changelog_path",
    "max_history_pages",
    "max_history_candidates",
)

# Substrings Discord refuses in a webhook's username, which it answers with HTTP 400: the
# announcement would fail on every deploy, so the value is refused here instead.
_DISCORD_USERNAME_FORBIDDEN = ("discord", "clyde", "@", "#", ":", "```")
_CHANGELOG_PATH = re.compile(r"^[A-Za-z0-9._/-]+$")


@dataclass(frozen=True)
class AnnounceConfig:
    """`[announce]`: the changelog `vibey-gh announce` posts after a docs deploy (12.e).

    The webhook is a repository secret named by `webhook_secret`, never a value in this
    file. Every key has a default that is a working announcement, so an adopter writes only
    what differs (ADR-0018):

    - `max_changes` (8): lines listed before `…and N more`. A breaking change is never
      counted against it and never dropped: it is listed first, and only when breaking
      changes alone overflow the message are the rest counted, by name, as breaking.
    - `max_subject_chars` (100): a longer description is cut with an ellipsis.
    - `max_message_chars` (2000): Discord's content limit, and the ceiling of this key.
    - `include_other` (true): whether types in no named group are listed under
      `other_group` or only counted.
    - `groups`: `[announce.groups]` maps a group's label to its types, in display order.
    - `type_words`: `[announce.type_words]` overrides the word a type prefix becomes.
    - `noise_patterns`: regular expressions over the subject; a match is hidden and counted.
    - `link_pull_requests`, `link_compare`, `link_surfaces`: which links the message carries.
    - `suppress_embeds` (true): post with Discord's no-link-preview flag.
    - `changelog_path` (CHANGELOG.md): a release announces this file's section for its
      version, the release's own notes.
    - `max_history_pages` (10): how many pages of 100 runs, and of 100 compared commits,
      are read looking for the previous announcement and the commits since it; 10 is also
      the most, because the Actions API serves a status-filtered run listing only to its
      1000th result. Commits beyond are counted; a history with no accepted announcement
      inside the window re-anchors, and says so (10.g).
    - `max_history_candidates` (20): how many runs for the branch whose announcement was
      NOT accepted are read (one jobs call each) before the history is called structural
      and the announcement re-anchors, saying so, rather than paging on or staying unknown
      on every run from then on.
    """

    enabled: bool = True
    webhook_secret: str = "DISCORD_WEBHOOK_URL"
    username: str = "vibey"
    max_changes: int = 8
    max_subject_chars: int = 100
    max_message_chars: int = DISCORD_CONTENT_LIMIT
    include_other: bool = True
    breaking_group: str = "Breaking"
    other_group: str = "Other"
    groups: tuple[tuple[str, tuple[str, ...]], ...] = DEFAULT_ANNOUNCE_GROUPS
    type_words: tuple[tuple[str, str], ...] = DEFAULT_ANNOUNCE_TYPE_WORDS
    noise_patterns: tuple[str, ...] = DEFAULT_ANNOUNCE_NOISE
    link_pull_requests: bool = True
    link_compare: bool = True
    link_surfaces: bool = True
    suppress_embeds: bool = True
    changelog_path: str = "CHANGELOG.md"
    max_history_pages: int = 10
    max_history_candidates: int = 20

    def __post_init__(self) -> None:
        for name in (
            "enabled",
            "include_other",
            "link_pull_requests",
            "link_compare",
            "link_surfaces",
            "suppress_embeds",
        ):
            if not isinstance(getattr(self, name), bool):
                raise TypeError(f"announce.{name} must be true or false")
        if (
            not isinstance(self.webhook_secret, str)
            or not SECRET_NAME_PATTERN.fullmatch(self.webhook_secret)
            # GitHub reserves the prefix: no repository secret can be named GITHUB_*.
            or self.webhook_secret.upper().startswith("GITHUB_")
        ):
            raise ValueError(
                f"announce.webhook_secret is not a valid secret name: {self.webhook_secret!r}"
            )
        if not isinstance(self.username, str) or not self.username.strip():
            raise ValueError("announce.username must be 1 to 80 characters")
        if len(self.username) > 80:
            raise ValueError("announce.username must be 1 to 80 characters")
        lowered = self.username.lower()
        if lowered.strip() in ("everyone", "here") or any(
            word in lowered for word in _DISCORD_USERNAME_FORBIDDEN
        ):
            raise ValueError(
                f"announce.username {self.username!r} is one Discord refuses: no"
                f" {', '.join(_DISCORD_USERNAME_FORBIDDEN)}, 'everyone' or 'here'"
            )
        for name, low, high in (
            ("max_changes", 1, 50),
            ("max_subject_chars", 20, 400),
            ("max_message_chars", 200, DISCORD_CONTENT_LIMIT),
            ("max_history_pages", 1, 10),
            ("max_history_candidates", 1, 100),
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
                raise ValueError(f"announce.{name} must be an integer from {low} to {high}")
        labels = [self.breaking_group, self.other_group, *(label for label, _ in self.groups)]
        if not all(isinstance(label, str) for label in labels):
            raise TypeError("announce group labels, breaking_group and other_group are text")
        if any(not label.strip() for label in labels) or len(set(labels)) != len(labels):
            raise ValueError(
                "announce group labels, breaking_group and other_group must be non-empty"
                " and distinct"
            )
        seen: set[str] = set()
        for label, types in self.groups:
            if not types:
                raise ValueError(f"announce.groups.{label} names no type")
            for kind in types:
                if not _ANNOUNCE_TYPE.fullmatch(kind):
                    raise ValueError(f"announce.groups.{label}: {kind!r} is not a commit type")
                if kind in seen:
                    raise ValueError(f"announce.groups: {kind!r} is in more than one group")
                seen.add(kind)
        for kind, word in self.type_words:
            if not _ANNOUNCE_TYPE.fullmatch(kind) or not word.strip():
                raise ValueError(f"announce.type_words: {kind!r} = {word!r} is not usable")
        for pattern in self.noise_patterns:
            try:
                re.compile(pattern)
            except re.error as exc:
                raise ValueError(f"announce.noise_patterns: {pattern!r}: {exc}") from exc
        path = PurePosixPath(self.changelog_path)
        # It is also written, raw, into a link the message carries: nothing that could close
        # the link's `(<…>)` or start another is allowed in it.
        if (
            not _CHANGELOG_PATH.fullmatch(self.changelog_path)
            or path.is_absolute()
            or ".." in path.parts
        ):
            raise ValueError(
                "announce.changelog_path must be a repository-relative path of letters,"
                " digits and . _ / -"
            )

    @classmethod
    def from_table(cls, section: TomlTable) -> AnnounceConfig:
        """`[announce]` as TOML hands it over, with its structured keys frozen in order."""
        groups = section.get("groups", {label: list(types) for label, types in cls.groups})
        words = section.get("type_words", {})
        noise = section.get("noise_patterns", list(cls.noise_patterns))
        if not isinstance(groups, dict) or not all(isinstance(v, list) for v in groups.values()):
            raise ValueError('announce.groups must be a table of label = ["type", ...]')
        if not isinstance(words, dict) or not all(isinstance(v, str) for v in words.values()):
            raise ValueError('announce.type_words must be a table of type = "Word"')
        if not isinstance(noise, list) or not all(isinstance(v, str) for v in noise):
            raise ValueError("announce.noise_patterns must be a list of strings")
        # An override replaces one word and keeps the rest, so naming `docs = "Guide"` does
        # not silently turn every other type back into its bare prefix.
        merged = dict(cls.type_words) | words
        scalars = {name: section[name] for name in _ANNOUNCE_SCALARS if name in section}
        return cls(
            **scalars,
            groups=tuple((str(label), tuple(types)) for label, types in groups.items()),
            type_words=tuple(merged.items()),
            noise_patterns=tuple(noise),
        )


@dataclass(frozen=True)
class YankConfig:
    """Report which releases an index holds below the one just published.

    Named `yank` because that is what a human does with the list. **Nothing here yanks
    anything: PyPI provides no way to.** The legacy upload endpoint answers `405 Method Not
    Allowed` for `:action=yank`, the `/manage/...` route the web UI uses is CSRF-protected
    against non-browser callers, and programmatic access is an open upstream request
    (pypa/packaging-problems#633, pypi/warehouse#12708). No token changes that. See
    vibey_gh/yank.py.

    That is arguably correct. PEP 592 defines a yanked release as one with "a serious
    problem which should prevent it from being installed" — a distress signal, not a
    tidiness marker. Installers still resolve a yanked version when a pin demands one, so
    nothing is reclaimed; what changes is that everyone pinned to it starts seeing a warning
    about a release that may be fine. The manual click keeps that deliberate.

    Off by default on both indexes and separately switchable, because even the report is
    noise for a repository that does not want it. The version just published is never
    listed, whatever these are set to.
    """

    pypi: bool = False
    testpypi: bool = False
    # How many releases below the newest to leave alone, so a rollback target survives.
    # 0 reports everything superseded.
    keep: int = 0
    # Article V.4 of the Constitution: a RATIFIED change to any of these files supersedes
    # every previous release, zero exceptions — `keep` and the per-index switches above are
    # overridden for that release. fnmatch globs, repository-relative.
    governance_paths: tuple[str, ...] = (
        "docs/constitution.md",
        "docs/commandments.md",
        "docs/bill-of-rights.md",
        "docs/sd-*.md",
    )

    def __post_init__(self) -> None:
        if self.keep < 0:
            raise ValueError("yank.keep must not be negative")


# The two enumerated `merge_queue` parameters, as GitHub defines them. Named here rather
# than inlined in a check so an error can print the whole set and a reader can see the
# choices without opening the API reference.
MERGE_QUEUE_MERGE_METHODS = ("MERGE", "SQUASH", "REBASE")
MERGE_QUEUE_GROUPING_STRATEGIES = ("ALLGREEN", "HEADGREEN")


@dataclass(frozen=True)
class MergeQueueConfig:
    """The merge queue declared for one permanent branch (ADR-0036).

    All seven of GitHub's `merge_queue` parameters are fields, because the API requires
    all seven and a value hard-coded here would be a decision taken away from the next
    adopter, silently (ADR-0018). The defaults are the shape this repository runs, not a
    claim about anyone else's branch flow.

    `enabled` defaults to false. A merge queue changes when and how every merge happens
    for everyone who uses the repository, and switching that on by upgrading a tool would
    be a behaviour change nobody asked for.
    """

    enabled: bool = False
    merge_method: str = "SQUASH"
    grouping_strategy: str = "ALLGREEN"
    check_response_timeout_minutes: int = 60
    max_entries_to_build: int = 5
    max_entries_to_merge: int = 5
    min_entries_to_merge: int = 1
    min_entries_to_merge_wait_minutes: int = 5

    def __post_init__(self) -> None:
        if self.merge_method not in MERGE_QUEUE_MERGE_METHODS:
            raise ValueError(
                "rulesets.merge_queue.merge_method must be one of "
                f"{', '.join(MERGE_QUEUE_MERGE_METHODS)}, got {self.merge_method!r}"
            )
        if self.grouping_strategy not in MERGE_QUEUE_GROUPING_STRATEGIES:
            raise ValueError(
                "rulesets.merge_queue.grouping_strategy must be one of "
                f"{', '.join(MERGE_QUEUE_GROUPING_STRATEGIES)}, got {self.grouping_strategy!r}"
            )
        for name, value, low, high in (
            ("check_response_timeout_minutes", self.check_response_timeout_minutes, 1, 360),
            ("max_entries_to_build", self.max_entries_to_build, 1, 100),
            ("max_entries_to_merge", self.max_entries_to_merge, 1, 100),
            ("min_entries_to_merge", self.min_entries_to_merge, 1, 100),
            ("min_entries_to_merge_wait_minutes", self.min_entries_to_merge_wait_minutes, 0, 360),
        ):
            if not low <= value <= high:
                raise ValueError(
                    f"rulesets.merge_queue.{name} must be between {low} and {high}, got {value}"
                )
        if self.min_entries_to_merge > self.max_entries_to_merge:
            # A floor above the ceiling is a queue that can never merge a group: it would
            # wait for more entries than it is ever allowed to take.
            raise ValueError(
                "rulesets.merge_queue.min_entries_to_merge must not exceed max_entries_to_merge"
            )


@dataclass(frozen=True)
class RulesetConfig:
    """Declared branch-protection policy for one permanent branch.

    `allow_force_pushes` and `allow_deletions` are rejected outright rather than merely
    defaulted, because this config shape only ever targets a permanent branch: the
    non-deletion, non-rewrite guarantee this project claims cannot become one keystroke
    away from silently disabled.
    """

    required_checks: tuple[str, ...] = ()
    strict_required_checks: bool = True
    required_approvals: int = 0
    dismiss_stale_reviews: bool = True
    # A review from the owner CODEOWNERS names, on a pull request touching an owned path.
    # False by default because it is inert without a CODEOWNERS file and, with one, blocks
    # every pull request touching an owned path until that owner approves -- a decision
    # about who may merge what, which an upgrade must never make for an adopter.
    require_code_owner_review: bool = False
    require_conversation_resolution: bool = True
    require_linear_history: bool = True
    require_signed_commits: bool = False
    allow_force_pushes: bool = False
    allow_deletions: bool = False
    bypass_actors: tuple[str, ...] = DEFAULT_RULESET_BYPASS_ACTORS
    merge_queue: MergeQueueConfig = MergeQueueConfig()
    # The merge methods a pull request into this branch may use, per branch. Empty is
    # "not declared": the rule carries no restriction and the forge's own default (every
    # method the repository allows) stands, so upgrading never narrows anybody's merges.
    # A release branch promoted by rebase declares ("rebase",): the one hand-run squash of
    # a promotion concatenated 221 commit messages into one body, a quoted skip-ci marker
    # among them, and GitHub then ran no push workflow on the release branch at all.
    allowed_merge_methods: tuple[str, ...] = ()
    # GitHub's `code_coverage` rule: the line-coverage percentage a pull request must reach
    # (`minimum_coverage`) and the most it may drop against the default branch
    # (`max_coverage_drop`), both 0-100. Absent is "not declared" and sends no rule, so an
    # upgrade never starts blocking anybody's merges on coverage data they never uploaded.
    # Declaring either one declares the rule; the other is then left out of the payload.
    # The forge echoes an unset threshold as null but refuses a null one on input (422).
    minimum_coverage: int | float | None = None
    max_coverage_drop: int | float | None = None
    # Rule types that must NOT exist on this branch's ruleset. The reconciler otherwise
    # carries forward every live rule the declaration does not name (a silent deletion of
    # someone's rule is the worse failure), so removing one needs a declaration of its own:
    # a type listed here is dropped from the payload and reported, and `rulesets --check`
    # fails while it is live. Empty is "none declared absent". A type that this policy also
    # declares is refused at load: the two statements cannot both hold.
    absent_rules: tuple[str, ...] = ()

    @staticmethod
    def _coverage_percent(name: str, value: object) -> None:
        """Refuse a coverage threshold the forge would reject, naming the key.

        A method, not a module function, because only this class reads these two keys.
        `bool` is refused first: it is an `int` to Python, and `true` read as 1% would be
        a floor nobody meant.
        """
        if value is None:
            return
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise TypeError(f"rulesets.{name} must be a number from 0 to 100, got {value!r}")
        if not math.isfinite(value) or not 0 <= value <= 100:
            raise ValueError(f"rulesets.{name} must be a number from 0 to 100, got {value!r}")

    @property
    def declares_code_coverage(self) -> bool:
        """Whether this branch declares GitHub's `code_coverage` rule at all."""
        return self.minimum_coverage is not None or self.max_coverage_drop is not None

    @property
    def declared_rule_types(self) -> set[str]:
        """The rule types `vibey.infrastructure.gh.rulesets.desired_rules` renders for this policy.

        Mirrored here, not imported, because `rulesets` imports this module; a test holds
        the two lists equal. `absent_rules` is validated against it at construction.
        """
        kinds = {"deletion", "non_fast_forward", "pull_request"}
        for kind, declared in (
            ("required_linear_history", self.require_linear_history),
            ("required_signatures", self.require_signed_commits),
            ("required_status_checks", bool(self.required_checks)),
            ("merge_queue", self.merge_queue.enabled),
            ("code_coverage", self.declares_code_coverage),
        ):
            if declared:
                kinds.add(kind)
        return kinds

    def __post_init__(self) -> None:
        if any(not isinstance(kind, str) for kind in self.absent_rules):
            raise TypeError(
                f"rulesets.absent_rules entries must be strings, got {self.absent_rules!r}"
            )
        _unique_nonempty("rulesets.absent_rules", self.absent_rules)
        for kind in self.absent_rules:
            if kind in self.declared_rule_types:
                raise ValueError(
                    f"rulesets.absent_rules names {kind}, which this ruleset also declares; "
                    "remove one of the two"
                )
        self._coverage_percent("minimum_coverage", self.minimum_coverage)
        self._coverage_percent("max_coverage_drop", self.max_coverage_drop)
        _unique_nonempty("rulesets.allowed_merge_methods", self.allowed_merge_methods)
        unknown = sorted(set(self.allowed_merge_methods) - set(RULESET_MERGE_METHODS))
        if unknown:
            raise ValueError(
                "rulesets.allowed_merge_methods entries must be among "
                f"{', '.join(RULESET_MERGE_METHODS)}; got {', '.join(unknown)}"
            )
        if (
            self.allowed_merge_methods
            and self.merge_queue.enabled
            and self.merge_queue.merge_method.lower() not in self.allowed_merge_methods
        ):
            # A queue that merges by a method the branch refuses can never land anything.
            raise ValueError(
                f"rulesets.merge_queue.merge_method {self.merge_queue.merge_method} is not "
                "among rulesets.allowed_merge_methods"
            )
        if (
            self.merge_queue.enabled
            and self.require_linear_history
            and self.merge_queue.merge_method == "MERGE"
        ):
            # A ruleset that demands linear history and a queue that creates merge commits
            # is a configuration that cannot succeed. Refusing at load costs one error
            # once; allowing it costs a failed merge for every pull request queued.
            raise ValueError(
                "rulesets.merge_queue.merge_method MERGE conflicts with "
                "require_linear_history; use SQUASH or REBASE"
            )
        if self.allow_force_pushes:
            raise ValueError("rulesets: allow_force_pushes must not be true for a permanent branch")
        if self.allow_deletions:
            raise ValueError("rulesets: allow_deletions must not be true for a permanent branch")
        _unique_nonempty("rulesets.required_checks", self.required_checks)
        _unique_nonempty("rulesets.bypass_actors", self.bypass_actors)
        if not 0 <= self.required_approvals <= 6:
            raise ValueError("rulesets.required_approvals must be between 0 and 6")
        for actor in self.bypass_actors:
            actor_type, sep, actor_id = actor.partition(":")
            actor_type = actor_type.strip()
            if actor_type in IDLESS_BYPASS_ACTOR_TYPES:
                if sep:
                    raise ValueError(
                        f"rulesets.bypass_actors: {actor_type} takes no id, got {actor!r}"
                    )
                continue
            if not sep or not actor_type or not actor_id.strip().isdigit():
                raise ValueError(f"rulesets.bypass_actors entry is malformed: {actor!r}")


@dataclass(frozen=True)
class RulesetsConfig:
    """Whether and how declared repository rulesets are reconciled.

    Branch names are not configured here — `[rulesets.integration]` always targets
    `branches.integration` and `[rulesets.release]` always targets `branches.release`, so a
    repository that renamed either branch does not have to repeat the name.
    """

    enabled: bool = True
    integration: RulesetConfig = RulesetConfig(
        required_checks=DEFAULT_INTEGRATION_RULESET_CHECKS, required_approvals=0
    )
    release: RulesetConfig = RulesetConfig(
        required_checks=DEFAULT_RELEASE_RULESET_CHECKS,
        required_approvals=1,
        # The release branch is promoted by a rebase, not a squash, so its queue must be
        # told so here too -- inert while the queue is off, wrong the moment it is on.
        merge_queue=MergeQueueConfig(merge_method="REBASE"),
    )


@dataclass(frozen=True)
class RepositoryProfileConfig:
    enabled: bool = True
    description: str = ""
    topics: tuple[str, ...] = (
        "automation",
        "continuous-delivery",
        "documentation",
        "github-actions",
        "release-automation",
    )
    has_issues: bool = True
    has_projects: bool = True
    has_wiki: bool = False
    has_discussions: bool = True
    allow_squash_merge: bool = True
    allow_merge_commit: bool = False
    allow_rebase_merge: bool = True
    allow_auto_merge: bool = True
    delete_branch_on_merge: bool = False
    web_commit_signoff_required: bool = True
    vulnerability_alerts: bool = True
    automated_security_fixes: bool = True
    # The title and body a squash merge proposes, as the forge's API names them. Empty is
    # "not managed" and sends nothing, so an upgrade never changes an adopter's merges.
    # GitHub's own default is COMMIT_OR_PR_TITLE with COMMIT_MESSAGES -- every commit
    # message in the pull request concatenated into the body -- and that is how one quoted
    # skip-ci marker, carried in from a branch's history, turned off every push workflow on
    # a release (vibey #1244). PR_TITLE with PR_BODY is the pairing that cannot carry a
    # commit subject the author never read.
    squash_merge_commit_title: str = ""
    squash_merge_commit_message: str = ""
    # Does a live setting that differs from this declaration FAIL `check --ci`, or is it an
    # advisory line? A key rather than a hard-coded judgment (ADR-0018), advisory by default:
    # an adopter upgrading into the release that added the audit would otherwise go red for
    # drift that was already there.
    fail_check: bool = False

    # The flags the forge stores as booleans, in the order they are sent. One list for the
    # writer (`repository-profile.yml`) and the auditor (`ProfileDrift`), so they cannot
    # disagree about which settings this table manages (12.c).
    FLAGS: ClassVar[tuple[str, ...]] = (
        "has_issues",
        "has_projects",
        "has_wiki",
        "has_discussions",
        "allow_squash_merge",
        "allow_merge_commit",
        "allow_rebase_merge",
        "allow_auto_merge",
        "delete_branch_on_merge",
        "web_commit_signoff_required",
        "vulnerability_alerts",
        "automated_security_fixes",
    )
    # Managed only when declared: empty means "not managed" and sends and verifies nothing.
    OPTIONAL_TEXT: ClassVar[tuple[str, ...]] = (
        "squash_merge_commit_title",
        "squash_merge_commit_message",
    )

    def settings(self) -> dict[str, bool | str]:
        """Every setting this table manages, as the workflow sends it and the audit reads it."""
        managed: dict[str, bool | str] = {name: getattr(self, name) for name in self.FLAGS}
        managed.update(
            {name: getattr(self, name) for name in self.OPTIONAL_TEXT if getattr(self, name)}
        )
        return managed

    def __post_init__(self) -> None:
        if self.squash_merge_commit_title not in ("", *SQUASH_TITLE_SOURCES):
            raise ValueError(
                "repository_profile.squash_merge_commit_title must be one of "
                f"{', '.join(SQUASH_TITLE_SOURCES)}"
            )
        if self.squash_merge_commit_message not in ("", *SQUASH_MESSAGE_SOURCES):
            raise ValueError(
                "repository_profile.squash_merge_commit_message must be one of "
                f"{', '.join(SQUASH_MESSAGE_SOURCES)}"
            )
        if bool(self.squash_merge_commit_title) != bool(self.squash_merge_commit_message):
            # The API takes the two together; half a declaration is sent as a request the
            # forge refuses, which reads as a failed reconcile rather than a config error.
            raise ValueError(
                "repository_profile.squash_merge_commit_title and "
                "squash_merge_commit_message are declared together or not at all"
            )
        if (
            self.squash_merge_commit_title == "COMMIT_OR_PR_TITLE"
            and self.squash_merge_commit_message != "COMMIT_MESSAGES"
        ):
            raise ValueError(
                "repository_profile.squash_merge_commit_title COMMIT_OR_PR_TITLE is only "
                "valid with squash_merge_commit_message COMMIT_MESSAGES"
            )
        if len(self.description) > 350:
            raise ValueError("repository_profile.description must be at most 350 characters")
        _unique_nonempty("repository_profile.topics", self.topics)
        if len(self.topics) > 20:
            raise ValueError("repository_profile.topics must contain at most 20 entries")
        if any(topic != topic.lower() or " " in topic for topic in self.topics):
            raise ValueError("repository_profile.topics must be lowercase and contain no spaces")


@dataclass(frozen=True)
class SkipMarkersConfig:
    """`[skip_markers]`: refuse a GitHub skip marker on its way into a permanent branch.

    GitHub runs no `push` or `pull_request` workflow for a commit whose message carries
    `[skip ci]` or one of its spellings (`SKIP_MARKERS`), or a `skip-checks: true` trailer.
    On the release branch that means no CI, no publish, no tag and no documentation, and
    nothing fails to say so: the 3.0.0 promotion was squashed by hand, its body quoted old
    estimate subjects carrying the marker, and every push workflow on `main` was skipped.

    `exempt_authors` names commit authors -- an exact name or e-mail -- whose own commit
    messages may carry a marker, for an automation that deliberately skips CI on its own
    bookkeeping commits. Empty by default: nothing is exempt until somebody says so. An
    exemption never covers a pull request's title or body, which become the squash commit
    a person merges, and never a pull request into the release branch, whose push is the
    publish itself.
    """

    enabled: bool = True
    exempt_authors: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _unique_nonempty("skip_markers.exempt_authors", self.exempt_authors)


# The fragment types a `<slug>.<type>.md` file may name, each with the `### ` heading its
# entries are filed under, in the order the headings appear under the unreleased section.
# The titles are the ones this project's changelogs already use (conventional-changelog's
# spellings), so a repository adopting fragments keeps the headings its history carries.
DEFAULT_CHANGELOG_TYPES = (
    ("breaking", "BREAKING CHANGES"),
    ("feature", "Features"),
    ("fix", "Bug Fixes"),
    ("perf", "Performance Improvements"),
    ("refactor", "Code Refactoring"),
    ("removed", "Removed"),
    ("docs", "Documentation"),
    ("chore", "Miscellaneous Chores"),
)
# A type is the middle of `<slug>.<type>.md`, so it can never hold the dot that separates it.
_CHANGELOG_TYPE = re.compile(r"[a-z][a-z0-9-]*")
_RELEASE_PLACEHOLDER = re.compile(r"\{([^{}]*)\}")


def _repository_relative(name: str, value: object) -> str:
    """A repository-relative POSIX path, normalised, or a ValueError naming the key."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty repository-relative path")
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or "\\" in value:
        raise ValueError(f"{name} must be a repository-relative path: {value!r}")
    return str(path)


@dataclass(frozen=True)
class ChangelogFileConfig:
    """One `[[changelog.files]]` entry: a changelog and the directory its fragments wait in.

    `fragments` defaults to `changelog.d` beside the changelog. `unreleased` is the heading
    text of the section fragments are folded into (`## <unreleased>`), matched without
    regard to case and created where absent. `versioned` says whether a release turns that
    section into `## <release_heading>` and opens a fresh one above it: true for a changelog
    with a section per version, false for one whose unreleased section is all it keeps.
    """

    changelog: str
    fragments: str = ""
    unreleased: str = "[Unreleased]"
    versioned: bool = True

    def __post_init__(self) -> None:
        changelog = _repository_relative("changelog.files.changelog", self.changelog)
        object.__setattr__(self, "changelog", changelog)
        default = str(PurePosixPath(changelog).parent / "changelog.d")
        fragments = _repository_relative("changelog.files.fragments", self.fragments or default)
        if fragments == ".":
            raise ValueError("changelog.files.fragments must name a directory, not the root")
        object.__setattr__(self, "fragments", fragments)
        if not isinstance(self.unreleased, str) or not self.unreleased.strip():
            raise ValueError("changelog.files.unreleased must be a non-empty heading")
        if "\n" in self.unreleased or "\r" in self.unreleased:
            raise ValueError("changelog.files.unreleased must be a single line")
        if not isinstance(self.versioned, bool):
            raise ValueError("changelog.files.versioned must be a boolean")  # noqa: TRY004


@dataclass(frozen=True)
class ChangelogConfig:
    """`[changelog]`: one fragment file per change, folded into the changelog at release.

    Every pull request used to edit the same `## [Unreleased]` lines, so concurrent pull
    requests conflicted on every merge -- and a `merge=union` attribute does not help on
    GitHub, whose mergeability never runs a custom merge driver, and can silently duplicate
    a heading where it does run. A fragment is a new file whose name no other change takes,
    so it cannot conflict. `vibey-gh changelog assemble` folds the fragments in and deletes
    them; `vibey-gh promote` does that, and cuts the version's section, in the release
    commit. `vibey-gh changelog check` refuses a pull request that changes a `require_for`
    path without adding a fragment (unless it carries `skip_label`), that adds a malformed
    one, or that edits an unreleased section by hand.

    Off by default, so an adopter's pull requests and releases are unchanged until it
    declares the table.
    """

    enabled: bool = False
    files: tuple[ChangelogFileConfig, ...] = (ChangelogFileConfig("CHANGELOG.md"),)
    types: tuple[tuple[str, str], ...] = DEFAULT_CHANGELOG_TYPES
    require_for: tuple[str, ...] = ()
    skip_label: str = "no-changelog"
    release_heading: str = "[{version}] ({date})"

    def __post_init__(self) -> None:
        if not isinstance(self.enabled, bool):
            raise ValueError("changelog.enabled must be a boolean")  # noqa: TRY004
        if self.enabled and not self.files:
            raise ValueError("changelog.files must name at least one changelog when enabled")
        for key, values in (
            ("changelog.files.changelog", [entry.changelog for entry in self.files]),
            ("changelog.files.fragments", [entry.fragments for entry in self.files]),
        ):
            if len(set(values)) != len(values):
                raise ValueError(f"{key} entries must be unique")
        if not self.types:
            raise ValueError("changelog.types must declare at least one type")
        for kind, title in self.types:
            if not _CHANGELOG_TYPE.fullmatch(kind):
                raise ValueError(
                    f"changelog.types keys must be lowercase words joined by hyphens: {kind!r}"
                )
            if not isinstance(title, str) or not title.strip() or "\n" in title:
                raise ValueError(f"changelog.types.{kind} must be a one-line heading")
        titles = [title.strip().lower() for _, title in self.types]
        if len(set(titles)) != len(titles):
            raise ValueError("changelog.types headings must be unique")
        _unique_nonempty("changelog.require_for", self.require_for)
        for pattern in self.require_for:
            if pattern.startswith("/"):
                raise ValueError(
                    "changelog.require_for entries are repository-root relative,"
                    f" without a leading '/': {pattern!r}"
                )
        if not isinstance(self.skip_label, str) or "\n" in self.skip_label:
            raise ValueError("changelog.skip_label must be a one-line label name")
        if not isinstance(self.release_heading, str) or "\n" in self.release_heading:
            raise ValueError("changelog.release_heading must be a single line")
        names = set(_RELEASE_PLACEHOLDER.findall(self.release_heading))
        if "version" not in names or not names <= {"version", "date"}:
            raise ValueError(
                "changelog.release_heading must contain {version} and no placeholder but"
                f" {{version}} and {{date}}: {self.release_heading!r}"
            )

    @property
    def titles(self) -> dict[str, str]:
        """Each type's heading, in the configured order."""
        return dict(self.types)

    @classmethod
    def from_table(cls, table: Mapping[str, object]) -> ChangelogConfig:
        """`[changelog]` as written, every absent key falling back to the default.

        `types` is a table whose order is the headings' order; `files` an array of tables.
        """
        known = {f.name for f in dataclasses.fields(cls)}
        unknown = sorted(set(table) - known)
        if unknown:
            raise ValueError(f"changelog: unknown key(s) {', '.join(unknown)}")
        values: dict[str, object] = {
            key: table[key] for key in ("enabled", "skip_label", "release_heading") if key in table
        }
        if "require_for" in table:
            patterns = table["require_for"]
            if not isinstance(patterns, list) or not all(isinstance(p, str) for p in patterns):
                raise ValueError("changelog.require_for must be a list of strings")
            values["require_for"] = tuple(patterns)
        if "types" in table:
            types = table["types"]
            if not isinstance(types, Mapping):
                raise ValueError("changelog.types must be a table of type = heading")
            values["types"] = tuple((str(kind), title) for kind, title in types.items())
        if "files" in table:
            files = table["files"]
            if not isinstance(files, list) or not all(isinstance(f, Mapping) for f in files):
                raise ValueError("changelog.files must be an array of tables")
            entry_keys = {f.name for f in dataclasses.fields(ChangelogFileConfig)}
            parsed = []
            for entry in files:
                extra = sorted(set(entry) - entry_keys)
                if extra:
                    raise ValueError(f"changelog.files: unknown key(s) {', '.join(extra)}")
                if "changelog" not in entry:
                    raise ValueError("changelog.files entries must name a changelog")
                parsed.append(ChangelogFileConfig(**dict(entry)))
            values["files"] = tuple(parsed)
        return cls(**values)  # type: ignore[arg-type]


# The severities `npm audit --audit-level` accepts, least to most severe.
AUDIT_LEVELS = ("low", "moderate", "high", "critical")
# What `advisory-check` does when the advisory service cannot answer: refuse the run, or
# record an unaudited workspace as a warning and carry on.
UNAVAILABLE_POLICIES = ("fail", "warn")


@dataclass(frozen=True)
class AdvisoriesConfig:
    """`[advisories]`: the dependency-advisory gate, and where its declared exceptions live.

    `vibey-gh advisory-check` fails on every advisory `npm audit` reports at `audit_level` or
    worse, exactly as `npm audit --audit-level=<level>` does, unless `exceptions_file` holds
    an exception for it. An exception is a decision somebody reviewed, not a skip: it names
    the advisory, the package and the workspace, says why the vulnerable code is not
    reached, and expires -- at most `max_exception_days` after it was added -- so it is
    re-decided rather than forgotten. The check prints every exception it honours and fails
    on one that has expired, one that no longer matches anything, and one whose package now
    has a patched release. `warn_days` before expiry it says so out loud.

    `on_unavailable` decides the one case the gate cannot decide: the advisory service
    itself is unreachable (a network timeout or a 5xx), so no audit happened. The default
    `fail` keeps the gate closed. `warn` prints `::warning::` naming the workspace and the
    reason, and does not block; it is opt-in, recorded here, and never applies to an audit
    npm did run -- a malformed report, a missing lockfile or a real advisory still fails.
    """

    audit_level: str = "high"
    exceptions_file: str = ".github/advisory-exceptions.toml"
    max_exception_days: int = 30
    warn_days: int = 7
    on_unavailable: str = "fail"

    def __post_init__(self) -> None:
        if self.audit_level not in AUDIT_LEVELS:
            raise ValueError(
                f"advisories.audit_level must be one of {', '.join(AUDIT_LEVELS)}:"
                f" {self.audit_level!r}"
            )
        if self.on_unavailable not in UNAVAILABLE_POLICIES:
            raise ValueError(
                f"advisories.on_unavailable must be one of"
                f" {', '.join(UNAVAILABLE_POLICIES)}: {self.on_unavailable!r}"
            )
        object.__setattr__(
            self,
            "exceptions_file",
            _repository_relative("advisories.exceptions_file", self.exceptions_file),
        )
        for key, value, floor in (
            ("max_exception_days", self.max_exception_days, 1),
            ("warn_days", self.warn_days, 0),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or value < floor:
                raise ValueError(f"advisories.{key} must be an integer of at least {floor}")
        if self.warn_days > self.max_exception_days:
            raise ValueError("advisories.warn_days must not exceed max_exception_days")

    @classmethod
    def from_table(cls, table: Mapping[str, object]) -> AdvisoriesConfig:
        """`[advisories]` as written, every absent key falling back to the default."""
        known = {f.name for f in dataclasses.fields(cls)}
        unknown = sorted(set(table) - known)
        if unknown:
            raise ValueError(f"advisories: unknown key(s) {', '.join(unknown)}")
        return cls(**dict(table))  # type: ignore[arg-type]


@dataclass(frozen=True)
class ForgeRetryConfig:
    """`[forge_retry]`: which forge failures a retrying `gh` call asks again after, and how.

    The hourly issue triage failed twice in a day on a GitHub that had answered every other
    call: `504 Gateway Timeout` on one label edit, and GraphQL's "Something went wrong
    while executing your query" on another. Both are the forge saying "not now", and the
    next attempt succeeds. Everything else -- a 404, a permission refusal, a validation
    error, a rate limit with no `Retry-After` to say when -- fails exactly as it did.

    `retries` further attempts, each `backoff_seconds` doubled per attempt already made and
    capped at `max_backoff_seconds`. A secondary rate limit is retried only when the answer
    carries `Retry-After`, after exactly that long -- and not at all when it asks for more
    than `max_retry_after_seconds`. Only calls that are safe to repeat use it: a 504 does
    not say whether the request landed.
    """

    retries: int = 3
    backoff_seconds: float = 5
    max_backoff_seconds: float = 60
    max_retry_after_seconds: float = 300
    transient_statuses: tuple[int, ...] = (502, 503, 504)
    transient_messages: tuple[str, ...] = ("Something went wrong while executing your query",)
    rate_limit_messages: tuple[str, ...] = ("secondary rate limit",)

    def __post_init__(self) -> None:
        if type(self.retries) is not int or not 0 <= self.retries <= 10:
            raise ValueError("forge_retry.retries must be a whole number from 0 to 10")
        for key in ("backoff_seconds", "max_backoff_seconds", "max_retry_after_seconds"):
            value = getattr(self, key)
            if type(value) not in (int, float) or not 0 <= value <= 3600:
                raise ValueError(f"forge_retry.{key} must be a number of seconds from 0 to 3600")
        if self.backoff_seconds > self.max_backoff_seconds:
            raise ValueError("forge_retry.backoff_seconds must not exceed max_backoff_seconds")
        statuses = self.transient_statuses
        if not all(type(status) is int and 500 <= status <= 599 for status in statuses):
            raise ValueError("forge_retry.transient_statuses must be 5xx status codes")
        if len(set(statuses)) != len(statuses):
            raise ValueError("forge_retry.transient_statuses entries must be unique")
        for key in ("transient_messages", "rate_limit_messages"):
            values = getattr(self, key)
            if not all(isinstance(value, str) for value in values):
                raise ValueError(f"forge_retry.{key} entries must be strings")
            _unique_nonempty(f"forge_retry.{key}", values)

    @classmethod
    def from_table(cls, table: Mapping[str, object]) -> ForgeRetryConfig:
        """`[forge_retry]` as written, every absent key falling back to the default."""
        known = {f.name for f in dataclasses.fields(cls)}
        unknown = sorted(set(table) - known)
        if unknown:
            raise ValueError(f"forge_retry: unknown key(s) {', '.join(unknown)}")
        values = dict(table)
        for key in ("transient_statuses", "transient_messages", "rate_limit_messages"):
            if key in values:
                if not isinstance(values[key], list):
                    raise ValueError(f"forge_retry.{key} must be a list")
                values[key] = tuple(values[key])  # type: ignore[arg-type]
        return cls(**values)  # type: ignore[arg-type]


@dataclass(frozen=True)
class BranchHealthConfig:
    """`[branch_health]`: a red permanent branch is announced, once, in one issue.

    develop was red for a day and four pull requests merged over a failing `gates` with
    nothing saying so. The watched checks default to the branch's own required checks
    (`[rulesets.*] required_checks`), which is the definition of "this branch is green"
    the repository already declares; `checks` overrides that list for both branches.
    `labels` must already exist on the forge; none are applied by default.
    """

    enabled: bool = True
    checks: tuple[str, ...] = ()
    labels: tuple[str, ...] = ()
    # `"<check>"` or `"<check> :: <step>"` -> the command that reproduces that failure
    # locally; `{test}` is replaced by the first failing test id the job log names. The
    # most specific key wins, and a check with no entry is reported as unmapped.
    reproduce: tuple[tuple[str, str], ...] = ()
    test_id_pattern: str = r"^FAILED (\S+)"
    # The most of a failed job's log that is read; past it the tail is kept and said so.
    log_bytes: int = 4 * 1024 * 1024

    def __post_init__(self) -> None:
        _unique_nonempty("branch_health.checks", self.checks)
        _unique_nonempty("branch_health.labels", self.labels)
        _unique_nonempty("branch_health.reproduce", tuple(key for key, _ in self.reproduce))
        if not all(command.strip() for _, command in self.reproduce):
            raise ValueError("branch_health.reproduce commands must be non-empty")
        try:
            re.compile(self.test_id_pattern)
        except re.error as exc:
            raise ValueError(f"branch_health.test_id_pattern is not a regex: {exc}") from exc
        if self.log_bytes < 1:
            raise ValueError("branch_health.log_bytes must be at least 1")

    @classmethod
    def from_table(cls, section: TomlTable) -> BranchHealthConfig:
        """`[branch_health]` as TOML hands it over, with `reproduce` frozen in order."""
        reproduce = section.get("reproduce", {})
        if not isinstance(reproduce, dict) or not all(
            isinstance(command, str) for command in reproduce.values()
        ):
            raise ValueError('branch_health.reproduce must be a table of "check" = "command"')
        scalars = {
            name: section[name]
            for name in ("enabled", "test_id_pattern", "log_bytes")
            if name in section
        }
        return cls(
            **scalars,
            checks=tuple(section.get("checks", ())),
            labels=tuple(section.get("labels", ())),
            reproduce=tuple((str(key), command) for key, command in reproduce.items()),
        )


@dataclass(frozen=True)
class PinActionsConfig:
    """`[pin_actions]`: how `vibey-gh pin-actions` keeps the commit pins fresh.

    A pin never moves by itself, and Dependabot cannot be told to skip only the managed
    workflows, so `pin-actions --refresh` is the one path that moves the pins in the
    hand-written files. `hold` names the `owner/repo` actions a refresh must leave on the
    commit they are on (a version known bad, a release under review); a held pin is reported
    and never counted stale. `labels` are applied when the weekly freshness check opens its
    one tracking issue; they must already exist on the forge.
    """

    hold: tuple[str, ...] = ()
    labels: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _unique_nonempty("pin_actions.hold", self.hold)
        _unique_nonempty("pin_actions.labels", self.labels)
        for action in self.hold:
            if not re.fullmatch(r"[A-Za-z0-9][\w.-]*/[\w.-]+", action):
                raise ValueError(f"pin_actions.hold entry {action!r} is not an owner/repo")

    @classmethod
    def from_table(cls, section: TomlTable) -> PinActionsConfig:
        """`[pin_actions]` as TOML hands it over."""
        return cls(
            hold=tuple(section.get("hold", ())),
            labels=tuple(section.get("labels", ())),
        )


@dataclass(frozen=True)
class DocumentationConfig:
    enabled: bool = True
    ai_maintenance: bool = True
    model: str = "claude-sonnet-5"
    required_files: tuple[str, ...] = DEFAULT_DOCUMENTATION_FILES
    # The living roadmap (doctrine, vibey-gh#211): every project keeps an active roadmap
    # until its goal is reached AND its humans declare it done. The contract accepts
    # either docs/roadmap.md or ROADMAP.md. Opting out here silences only the
    # deterministic check — the exact-head review still judges roadmap liveness.
    require_roadmap: bool = True
    production_label: str = "Production"
    preview_label: str = "Preview"
    production_indexing: bool = True
    preview_indexing: bool = False
    generate_robots: bool = True
    generate_sitemap_index: bool = True
    generate_llms_txt: bool = True
    generate_llms_full_txt: bool = True
    generate_json_ld: bool = True
    generate_book: bool = False
    generate_paper: bool = False
    # A command that judges the paper before the release surfaces render and publish it,
    # run from the repository root when `generate_paper` is on and `docs/paper.md` exists
    # (the vibey repository's is `python scripts/paper_publishability.py check`, the
    # mechanical half of its journal-publishability-criteria skill). A gate that fails
    # fails the docs job, so the paper is not published. Empty declares no gate, which the
    # workflow says out loud rather than passing over. One line: it is rendered into a
    # workflow step.
    paper_gate: str = ""
    # Render LaTeX on the published site: `$...$`/`$$...$$` math (protected from Markdown by
    # pymdownx.arithmatex) and ```latex theorem-like environments, typeset by a pinned,
    # checksummed MathJax served from the site itself rather than a CDN. Off by default,
    # because it turns every `$...$` pair in prose into math.
    math: bool = False
    bottom_nav: bool = True
    author_name: str = "Adam Matthew Steinberger"
    author_url: str = "https://vibewithadam.matthewsteinberger.com"
    # The paper's corresponding-author details. Both are stated in the rendered paper's
    # byline and provenance note when set, and omitted when empty; neither is invented.
    author_email: str = ""
    author_affiliation: str = ""
    # Everything below describes what a repository requires of ITS OWN documentation.
    # A project that installs vibey-gh documents its product, not this tool, so each of
    # these is empty until the repository declares it.
    readme_sections: tuple[str, ...] = ()
    automation_doc: str = DEFAULT_AUTOMATION_DOC
    automation_doc_sections: tuple[str, ...] = ()
    automation_doc_min_words: int = 0
    mermaid_terms: tuple[str, ...] = ()
    mermaid_min_edges: int = 0
    require_provenance: bool = False
    provenance_files: tuple[str, ...] = ("README.md", "docs/index.md")
    google_analytics_id: str = ""
    # Cookie consent for the analytics snippet. When set and a GA4 measurement ID is
    # configured, every published page and the channel-picker index deny analytics
    # storage by default (Google Consent Mode v2) and show an accept/decline banner
    # whose choice is remembered per browser. Off renders the plain gtag snippet,
    # and with no measurement ID nothing renders either way.
    cookie_consent: bool = True
    # --- Search & LLM optimisation for the published site. Every field is optional and
    # generic; the defaults derive from the repository so an unconfigured site still ships
    # complete metadata. ---
    # One or two emoji become a zero-asset SVG favicon (plus apple-touch-icon); an http(s)
    # URL or site-relative path is used verbatim.
    favicon: str = "📘"
    # Social preview image. Empty means GitHub's generated OpenGraph card for the
    # repository, which always exists and stays current.
    og_image: str = ""
    twitter_site: str = ""
    twitter_creator: str = ""
    keywords: tuple[str, ...] = ()
    author: str = ""
    theme_color: str = "#080b14"
    locale: str = "en_US"
    # Google Search Console "HTML tag" verification token — the content value of the
    # meta tag, not the whole tag. Rendered into every published page and the channel
    # index, which is what makes it survive redeploys; an uploaded verification FILE is
    # wiped every time release-surfaces rebuilds the Pages root.
    google_site_verification: str = ""
    # Repository-relative files copied by basename into the Pages root on every
    # release-surfaces deploy — the declared answer to Search Console's "HTML file"
    # verification, which a hand-uploaded file cannot give because the rebuild wipes
    # the Pages root. Empty copies nothing. A declared file that is missing from the
    # checkout fails the deploy rather than publishing without it.
    site_root_files: tuple[str, ...] = ()
    # What the published-site build installs. ProperDocs renders whatever the repository's
    # `properdocs.yml` declares, and a site that declares plugins or markdown extensions
    # cannot build without them — `properdocs` and its theme pull in none of that, so a
    # `--strict` build of a real documentation site fails on the first `mkdocs-gen-files`
    # or `pymdownx.*` it meets. Neither of these can be a default: the packages a site
    # needs follow from its own configuration, which is the adopter's.
    site_requirements: tuple[str, ...] = ()
    site_requirements_file: str = "docs/requirements.txt"
    # The directory holding the governance corpus -- the Constitution, the doctrines, the
    # commandments, the bill of rights and every standing subdoctrine -- relative to the
    # repository root. When set, every channel site publishes it as a Governance section,
    # which makes it chapters of the book, and every page, the channel chooser and llms.txt
    # link it (sub-doctrine 7.b, governance in plain sight). Copied from this single source
    # at build time, never committed twice. Empty publishes nothing.
    governance_source: str = ""
    # Where `vibey-gh corpus-index` writes the index, relative to the repository root; it is
    # shipped beside the site so the published law is integrity-checkable offline.
    corpus_index: str = "corpus-index.json"
    properdocs_version: str = "1.6.7"
    # Funding signage (#198): opt-in per currency, empty defaults — no default address
    # ever ships, because a payment default is one typo away from someone else's wallet.
    funding_bitcoin: str = ""
    funding_monero: str = ""
    funding_ethereum: str = ""
    funding_label: str = "Support this work"

    def __post_init__(self) -> None:
        if "\n" in self.paper_gate or "\r" in self.paper_gate:
            raise ValueError("documentation.paper_gate must be one line")
        for key in ("governance_source", "corpus_index"):
            value = getattr(self, key)
            if value and (
                value.startswith(("/", "~"))
                or ".." in PurePosixPath(value).parts
                or any(char.isspace() or char in "'\"$`\\" for char in value)
            ):
                raise ValueError(
                    f"documentation.{key} must be a repository-relative path without '..',"
                    f" whitespace or shell metacharacters: {value!r}"
                )
        if not self.corpus_index:
            raise ValueError("documentation.corpus_index must not be empty")
        _unique_nonempty("documentation.required_files", self.required_files)
        for name, values in (
            ("readme_sections", self.readme_sections),
            ("automation_doc_sections", self.automation_doc_sections),
            ("mermaid_terms", self.mermaid_terms),
            ("provenance_files", self.provenance_files),
        ):
            _unique_nonempty(f"documentation.{name}", values)
        for name, threshold in (
            ("automation_doc_min_words", self.automation_doc_min_words),
            ("mermaid_min_edges", self.mermaid_min_edges),
        ):
            if threshold < 0:
                raise ValueError(f"documentation.{name} must not be negative")
        # Payments are irreversible: a malformed address is a configuration ERROR,
        # never rendered. Shape only — it catches truncation, whitespace, and a
        # wrong-field paste; it cannot catch a valid-but-wrong address, which is why
        # the render is verbatim-from-config and every change is a reviewed,
        # fingerprinted commit.
        for name, value, pattern, shape in (
            (
                "funding_bitcoin",
                self.funding_bitcoin,
                r"bc1[ac-hj-np-z02-9]{11,87}|[13][a-km-zA-HJ-NP-Z1-9]{25,34}",
                "bech32 'bc1...' or legacy Base58",
            ),
            (
                "funding_monero",
                self.funding_monero,
                r"[48][1-9A-HJ-NP-Za-km-z]{94}(?:[1-9A-HJ-NP-Za-km-z]{11})?",
                "a 95- or 106-character address starting with 4 or 8",
            ),
            (
                "funding_ethereum",
                self.funding_ethereum,
                r"0x[0-9a-fA-F]{40}",
                "'0x' followed by 40 hex characters",
            ),
        ):
            if value and not re.fullmatch(pattern, value):
                raise ValueError(
                    f"documentation.{name} does not look like a valid address ({shape}): {value}"
                )
        if any(
            Path(value).is_absolute() or ".." in Path(value).parts for value in self.required_files
        ):
            raise ValueError("documentation.required_files must be repository-relative paths")
        _unique_nonempty("documentation.site_requirements", self.site_requirements)
        # Each requirement is shell-quoted where it is rendered, so ordinary specifier
        # punctuation is safe. A newline is not: it would end the `pip install` line and
        # begin an arbitrary command inside the workflow, so it is refused here rather
        # than quoted away, where the error can still name the field.
        for requirement in self.site_requirements:
            if any(character in requirement for character in "\r\n\x00"):
                raise ValueError(
                    f"documentation.site_requirements entry spans lines: {requirement!r}"
                )
        if self.site_requirements_file:
            path = Path(self.site_requirements_file)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError(
                    "documentation.site_requirements_file must be a repository-relative path"
                )
        if not self.properdocs_version.strip():
            raise ValueError("documentation.properdocs_version must not be empty")
        for name, value in (
            ("model", self.model),
            ("production_label", self.production_label),
            ("preview_label", self.preview_label),
            ("author_name", self.author_name),
            ("author_url", self.author_url),
        ):
            if not value.strip():
                raise ValueError(f"documentation.{name} must not be empty")
        # SEO fields land verbatim in rendered HTML and workflow YAML, so the cheap
        # injections are refused at load time rather than discovered on a published page.
        for name, value in (
            ("favicon", self.favicon),
            ("og_image", self.og_image),
            ("twitter_site", self.twitter_site),
            ("twitter_creator", self.twitter_creator),
            ("author", self.author),
            ("author_affiliation", self.author_affiliation),
            ("theme_color", self.theme_color),
            ("locale", self.locale),
        ):
            if any(ch in value for ch in '<>"\n'):
                raise ValueError(f"documentation.{name} must not contain HTML or quotes")
        # The address lands in a byline and a shell command line: one mailbox, one host,
        # nothing that could close a quote or start a second argument.
        if self.author_email and not re.match(
            r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$", self.author_email
        ):
            raise ValueError(
                f"documentation.author_email must be empty or a plain address: {self.author_email!r}"
            )
        for word in self.keywords:
            if any(ch in word for ch in '<>"\n,'):
                raise ValueError("documentation.keywords entries must be plain words")
        if self.theme_color and not re.match(r"^#[0-9a-fA-F]{3,8}$", self.theme_color):
            raise ValueError("documentation.theme_color must be a hex colour like #080b14")
        if self.google_site_verification and not re.match(
            r"^[A-Za-z0-9_-]{1,128}$", self.google_site_verification
        ):
            raise ValueError(
                "documentation.google_site_verification must be the bare token from the "
                "HTML-tag method (the content= value), not the whole tag"
            )
        _unique_nonempty("documentation.site_root_files", self.site_root_files)
        for entry in self.site_root_files:
            if (
                entry.startswith(("/", "~"))
                or ".." in PurePosixPath(entry).parts
                or any(char.isspace() or char in "'\"$`\\" for char in entry)
            ):
                raise ValueError(
                    "documentation.site_root_files entries must be repository-relative paths"
                    f" without '..', whitespace or shell metacharacters: {entry!r}"
                )
        basenames = [PurePosixPath(entry).name for entry in self.site_root_files]
        if len(set(basenames)) != len(basenames):
            raise ValueError(
                "documentation.site_root_files entries must have unique file names:"
                " each is copied by basename into the Pages root"
            )
        if self.google_analytics_id and not GOOGLE_ANALYTICS_ID_PATTERN.match(
            self.google_analytics_id
        ):
            raise ValueError(
                "documentation.google_analytics_id must be empty (disabled) or a GA4 "
                f"measurement ID matching 'G-<alphanumeric>': {self.google_analytics_id!r}"
            )


@dataclass(frozen=True)
class MarketplaceConfig:
    """`[marketplace]`: the one Claude Code marketplace at the repository root.

    `/plugin marketplace add owner/repo` reads only `<repo>/.claude-plugin/marketplace.json`.
    A monorepo whose plugin marketplaces are workspace members declares them here, and
    `vibey-gh marketplace` renders the root manifest from theirs — every plugin, its source
    re-rooted to the repository — while `check` reports drift. `name` is the root's own:
    Claude Code registers one marketplace per name per user, and each member's package
    still ships its manifest under its own name. Empty `members` is every standalone
    adopter: nothing rendered, nothing checked.
    """

    name: str = ""
    members: tuple[str, ...] = ()
    # The manifest's human description. Empty derives one from the members.
    description: str = ""
    # A second rendering for a package that ships the plugin trees flat, side by side
    # under one `plugins/` folder (vibey's wheel): every source becomes
    # `./plugins/<the source folder's last segment>`. A repository-relative path to the
    # `.json` it is written to; empty renders and checks nothing, which is every adopter
    # that ships no such package.
    packaged: str = ""

    def __post_init__(self) -> None:
        _unique_nonempty("marketplace.members", self.members)
        for member in self.members:
            if (
                member.startswith(("/", "~"))
                or ".." in PurePosixPath(member).parts
                or any(char.isspace() or char in "'\"$`\\" for char in member)
            ):
                raise ValueError(
                    "marketplace.members entries must be repository-relative paths without"
                    f" '..', whitespace or shell metacharacters: {member!r}"
                )
        if self.members and not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", self.name):
            raise ValueError(
                "marketplace.name must be kebab-case (it is what users type after '@')"
                f" when members are declared: {self.name!r}"
            )
        if self.name and not self.members:
            raise ValueError("marketplace.name is set but marketplace.members is empty")
        if self.packaged:
            if not self.members:
                raise ValueError("marketplace.packaged is set but marketplace.members is empty")
            if (
                self.packaged.startswith(("/", "~"))
                or ".." in PurePosixPath(self.packaged).parts
                or not self.packaged.endswith(".json")
                or any(char.isspace() or char in "'\"$`\\" for char in self.packaged)
            ):
                raise ValueError(
                    "marketplace.packaged must be a repository-relative .json path without"
                    f" '..', whitespace or shell metacharacters: {self.packaged!r}"
                )


@dataclass(frozen=True)
class EstimateConfig:
    """`[estimate]`: what `vibey-gh estimate` reads, and what each stage requires (#134).

    Every key has a default that reproduces the shipped behaviour, so an adopter writes
    only what differs (ADR-0018):

    - `offline` (true): the command never leaves this machine. It reads the machine's own
      memory, and the model runner only when the runner is on this machine; everything
      else stays `unknown` rather than being probed over the network.
    - `model` (empty): the local model the fit coordinates are measured against. Empty
      means `[pr_automation.fallback] model`, the model the local lane actually runs.
    - `stages` (empty): the pipeline, in order. Empty means the nine stages
      `vibey.infrastructure.gh.feasibility` declares, install through main-validation.
    - `requirements`: per stage, `"material.property" = minimum` on the 0..1 scale where
      1 is peak. A stage named here REPLACES that stage's default vector outright, so the
      file says exactly what the stage needs rather than a delta to be merged in one's
      head. Held as `(stage, ((coordinate, minimum), ...))` so the config stays frozen.
    - `report_first` (["agency"]): materials whose shortfalls lead the report. Agency is
      the common killer -- a run that cannot merge is infeasible however healthy the
      hardware -- so it is first by default.

    Only the SHAPE is checked here. Whether `agency` is a material and `develop` a stage
    is `vibey.infrastructure.gh.feasibility`'s vocabulary, and it is checked there, where the words are
    defined, rather than copied into a second list that could drift from them.
    """

    offline: bool = True
    model: str = ""
    stages: tuple[str, ...] = ()
    requirements: tuple[tuple[str, tuple[tuple[str, float], ...]], ...] = ()
    report_first: tuple[str, ...] = ("agency",)
    # Continuous delivery forecast outputs.  They are repository-relative by default so
    # the append-only history and the human page can travel with the code that produced
    # them.  A repository may point them at an archival mount or disable the writer at the
    # CLI without changing the calculus.
    forecast_ledger: str = ".vibey/delivery-estimates.jsonl"
    forecast_report: str = "docs/estimate.md"
    forecast_billing_ledger: str = ".vibey/billing-ledger.jsonl"
    forecast_phi_floor: float = 0.1
    forecast_phi_epsilon: float = 0.01
    forecast_phi_exponent: float = 1.0
    forecast_phi_unknown_factor: float = 1.0
    forecast_size_weights: tuple[tuple[str, float], ...] = (
        ("xs", 0.5),
        ("s", 1.0),
        ("m", 3.0),
        ("l", 6.0),
        ("xl", 12.0),
    )

    def __post_init__(self) -> None:
        _unique_nonempty("estimate.stages", self.stages)
        _unique_nonempty("estimate.report_first", self.report_first)
        _unique_nonempty("estimate.requirements", tuple(stage for stage, _ in self.requirements))
        for stage, needs in self.requirements:
            for coordinate, minimum in needs:
                material, dot, prop = coordinate.partition(".")
                if not material or not dot or not prop or "." in prop:
                    raise ValueError(
                        f"estimate.requirements.{stage}: {coordinate!r} is not 'material.property'"
                    )
                if isinstance(minimum, bool) or not isinstance(minimum, int | float):
                    invalid_minimum = True
                else:
                    invalid_minimum = not math.isfinite(minimum) or not 0.0 <= minimum <= 1.0
                if invalid_minimum:
                    raise ValueError(
                        f"estimate.requirements.{stage}.{coordinate} must be a number from"
                        f" 0 to 1, where 1 is peak: {minimum!r}"
                    )
        if not self.forecast_ledger.strip() or not self.forecast_report.strip():
            raise ValueError("estimate.forecast ledger and report paths must be non-empty")
        if not self.forecast_billing_ledger.strip():
            raise ValueError("estimate.forecast billing ledger path must be non-empty")
        floor = _finite_forecast_number("estimate.forecast_phi_floor", self.forecast_phi_floor)
        epsilon = _finite_forecast_number(
            "estimate.forecast_phi_epsilon", self.forecast_phi_epsilon
        )
        exponent = _finite_forecast_number(
            "estimate.forecast_phi_exponent", self.forecast_phi_exponent
        )
        unknown_factor = _finite_forecast_number(
            "estimate.forecast_phi_unknown_factor", self.forecast_phi_unknown_factor
        )
        if not 0.0 <= floor < 1.0:
            raise ValueError("estimate.forecast_phi_floor must be at least 0 and below 1")
        if epsilon <= 0:
            raise ValueError("estimate.forecast_phi_epsilon must be positive")
        if exponent <= 0:
            raise ValueError("estimate.forecast_phi_exponent must be positive")
        if unknown_factor < 1.0:
            raise ValueError("estimate.forecast_phi_unknown_factor must be at least 1")
        labels = tuple(label for label, _ in self.forecast_size_weights)
        _unique_nonempty("estimate.forecast_size_weights", labels)
        if any(
            _finite_forecast_number("estimate.forecast_size_weights", value) <= 0
            for _, value in self.forecast_size_weights
        ):
            raise ValueError("estimate.forecast_size_weights values must be positive")

    @classmethod
    def from_table(cls, section: TomlTable) -> EstimateConfig:
        """`[estimate]` as TOML hands it over, with each stage's table frozen."""
        raw = section.get("requirements", {})
        if not isinstance(raw, dict) or not all(isinstance(v, dict) for v in raw.values()):
            raise ValueError(
                "estimate.requirements must be a table of stage tables, e.g."
                ' [estimate.requirements.main] "agency.availability" = 1.0'
            )
        forecast = section.get("forecast", {})
        if not isinstance(forecast, dict):
            raise TypeError("estimate.forecast must be a table")
        weights = forecast.get(
            "size_weights",
            {"xs": 0.5, "s": 1.0, "m": 3.0, "l": 6.0, "xl": 12.0},
        )
        if not isinstance(weights, dict):
            raise TypeError("estimate.forecast.size_weights must be a table of label = weight")
        return cls(
            offline=bool(section.get("offline", True)),
            model=str(section.get("model", "")),
            stages=tuple(section.get("stages", ())),
            requirements=tuple((stage, tuple(needs.items())) for stage, needs in raw.items()),
            report_first=tuple(section.get("report_first", cls.report_first)),
            forecast_ledger=str(forecast.get("ledger", ".vibey/delivery-estimates.jsonl")),
            forecast_report=str(forecast.get("report", "docs/estimate.md")),
            forecast_billing_ledger=str(
                forecast.get("billing_ledger", ".vibey/billing-ledger.jsonl")
            ),
            forecast_phi_floor=_finite_forecast_number(
                "estimate.forecast.phi_floor", forecast.get("phi_floor", 0.1)
            ),
            forecast_phi_epsilon=_finite_forecast_number(
                "estimate.forecast.phi_epsilon", forecast.get("phi_epsilon", 0.01)
            ),
            forecast_phi_exponent=_finite_forecast_number(
                "estimate.forecast.phi_exponent", forecast.get("phi_exponent", 1.0)
            ),
            forecast_phi_unknown_factor=_finite_forecast_number(
                "estimate.forecast.unknown_factor", forecast.get("unknown_factor", 1.0)
            ),
            forecast_size_weights=tuple(
                (
                    str(label),
                    _finite_forecast_number(f"estimate.forecast.size_weights.{label}", value),
                )
                for label, value in weights.items()
            ),
        )


@dataclass(frozen=True)
class LocalModelsConfig:
    """`[local_models]`: how many runs of one local model run at once on a device (8.c, 8.j).

    `concurrent_runs` is the declaration (12.c), and it is checked against the device's own
    evidence by `vibey.infrastructure.gh.slots.SlotGate` rather than trusted:

    - `1` (the default) is 8.c as written -- one run at a time -- and needs no evidence.
    - `"measured"` takes whatever the calibration recorded for THIS device supports. No
      evidence, or evidence for a device this no longer is (another model digest, runner
      version, memory, accelerator or context window), means one, said out loud, with a
      calibration requested.
    - A number above one is refused -- one runs instead -- unless this device's evidence
      measured that number inside every bound below and faster than one.

    The bounds are declared here, not recorded with the evidence, so tightening one takes
    effect on the next decision without recalibrating: the gate re-judges the stored
    measurements against what this file says now.

    - `model` (empty): the model calibrated and gated. Empty means `[pr_automation.fallback]
      model`, the model the local lane runs.
    - `context_window` (65536): the context every slot is calibrated at -- the window the
      loop declares, so every recorded turn fits one slot.
    - `evidence_dir` (empty): where evidence lives. Empty means `$VIBEY_GH_SLOTS_DIR`, else
      `~/.local/state/vibey-gh/slots` -- on the device the evidence describes.
    - `max_runs` (8): the sweep's upper limit; it normally stops earlier, at a broken bound
      or a plateau.
    - `calibration_port` (11435): where the calibration runner listens, beside production.
    - `ollama_binary` (empty): the runner binary; empty means `ollama` on `PATH`, else the
      macOS app's bundled one.
    - `lock` (empty): a `mkdir` lock held for the whole calibration, shared with anything
      else that must not use the model at the same time. Empty takes no lock.
    """

    concurrent_runs: int | str = 1
    model: str = ""
    context_window: int = 65536
    evidence_dir: str = ""
    max_runs: int = 8
    calibration_port: int = 11435
    ollama_binary: str = ""
    lock: str = ""
    wired_ceiling_fraction: float = 0.80
    swap_growth_factor: float = 2.0
    swap_floor_mb_per_minute: float = 64.0
    fidelity_tolerance: float = 0.05
    min_throughput_gain: float = 0.10
    max_evidence_age_days: float = 30.0

    def __post_init__(self) -> None:
        runs = self.concurrent_runs
        if runs != "measured" and not (type(runs) is int and runs >= 1):
            raise ValueError(
                'local_models.concurrent_runs must be a whole number of at least 1, or "measured"'
            )
        if self.context_window < 1 or self.max_runs < 1:
            raise ValueError("local_models.context_window and max_runs must be at least 1")
        if not 0 < self.wired_ceiling_fraction <= 1:
            raise ValueError("local_models.wired_ceiling_fraction must be above 0 and at most 1")
        for name in (
            "swap_growth_factor",
            "swap_floor_mb_per_minute",
            "fidelity_tolerance",
            "min_throughput_gain",
            "max_evidence_age_days",
        ):
            if getattr(self, name) < 0:
                raise ValueError(f"local_models.{name} must not be negative")

    @classmethod
    def from_table(cls, section: TomlTable) -> LocalModelsConfig:
        known = {f.name for f in dataclasses.fields(cls)}
        return cls(**{key: value for key, value in section.items() if key in known})


@dataclass(frozen=True)
class GhConfig:
    root: Path
    text: str = DEFAULT_TEXT
    superseded_texts: tuple[str, ...] = DEFAULT_SUPERSEDED_TEXTS
    trailer: str = DEFAULT_TRAILER
    sources: tuple[str, ...] = DEFAULT_SOURCES
    version_files: tuple[str, ...] = ()
    content_paths: tuple[str, ...] = ()
    code_paths: tuple[str, ...] = ("src/",)
    # `[version] max_major`: the highest major the deriver may reach. A breaking-change
    # marker that would carry the version past it derives a minor instead, so a project
    # stays pre-1.0 (`0`) until the operator deletes the key. None is no ceiling.
    max_major: int | None = None
    # Commands (argv, never a shell line) that re-derive files embedding the version. Run
    # after every release bump; whatever they rewrite joins the release commit.
    version_regenerate: tuple[tuple[str, ...], ...] = ()
    # When the promotion workflow runs on a clock, beside following the merge train: its
    # `schedule` crons. The default is the weekly backstop; a repository that also wants a
    # monthly release adds one (`[promotion] schedules`).
    promotion_schedules: tuple[str, ...] = ("17 8 * * 1",)
    integration_branch: str = "develop"
    release_branch: str = "main"
    owner: str = ""
    trusted_authors: tuple[str, ...] = ()
    # Whether the merge train may bring a conflicting or behind branch forward itself,
    # by merging the integration branch into it locally, before reporting it as stuck.
    # A key rather than a constant (ADR-0018): the merge is an ordinary commit pushed to
    # somebody's topic branch, and a repository is entitled to say that no automation
    # writes to a branch it does not own. Off, the train reports the conflict exactly as
    # it did before and a person clears it.
    restack_conflicts: bool = True
    # Globs the merge train refuses to merge unattended: a pull request touching one is
    # reported as needing a human merge, and never reaches the `--admin` fallback that
    # would bypass a code-owner review (vibey.infrastructure.gh.protected_paths). Empty protects nothing,
    # which is how the train behaved before the key existed.
    protected_paths: tuple[str, ...] = ()
    ai: AiConfig = AiConfig()
    pr_automation: PrAutomationConfig = PrAutomationConfig()
    unattended_approval: UnattendedApprovalConfig = UnattendedApprovalConfig()
    issue_automation: IssueAutomationConfig = IssueAutomationConfig()
    realign: RealignConfig = RealignConfig()
    branch_sync: BranchSyncConfig = BranchSyncConfig()
    sabbath: SabbathConfig = SabbathConfig()
    autonomy: AutonomyConfig = AutonomyConfig()
    conversation: ConversationConfig = ConversationConfig()
    github_release: GithubReleaseConfig = GithubReleaseConfig()
    announce: AnnounceConfig = AnnounceConfig()
    yank: YankConfig = YankConfig()
    social_signals: SocialSignalsConfig = SocialSignalsConfig()
    tidy: TidyConfig = TidyConfig()
    platform: PlatformConfig = PlatformConfig()
    workflow_names: WorkflowNamesConfig = WorkflowNamesConfig()
    rulesets: RulesetsConfig = RulesetsConfig()
    repository_profile: RepositoryProfileConfig = RepositoryProfileConfig()
    skip_markers: SkipMarkersConfig = SkipMarkersConfig()
    changelog: ChangelogConfig = ChangelogConfig()
    advisories: AdvisoriesConfig = AdvisoriesConfig()
    forge_retry: ForgeRetryConfig = ForgeRetryConfig()
    branch_health: BranchHealthConfig = BranchHealthConfig()
    pin_actions: PinActionsConfig = PinActionsConfig()
    documentation: DocumentationConfig = DocumentationConfig()
    marketplace: MarketplaceConfig = MarketplaceConfig()
    estimate: EstimateConfig = EstimateConfig()
    local_models: LocalModelsConfig = LocalModelsConfig()
    runners: RunnersConfig = RunnersConfig()
    # Which bundled workflow templates this repository wants installed and kept current.
    # None means all of them, which is the right default for a repository adopting the
    # whole thing. A repository with its own richer workflows sets `workflows = []` and
    # keeps only the hooks and the CLI — otherwise `check` reports a permanent failure
    # for workflows it deliberately does not want.
    managed_workflows: tuple[str, ...] | None = None
    # Paths marked `merge=union` in `.gitattributes`. Appended to whatever the
    # repository already has there; an existing `.gitattributes` is never rewritten.
    union_merge_paths: tuple[str, ...] = DEFAULT_UNION_MERGE_PATHS
    # The distribution a rendered workflow or git hook installs this tooling from when
    # the repository has no copy of its own. `vibey_gh` is a PACKAGE inside the `vibey`
    # distribution and not a project of its own (ADR-0037), so the default names the
    # distribution that carries it. A key rather than a constant (sub-doctrine 12.c): a
    # fork, a mirror, or an internal index publishing this tooling under another name has
    # nowhere else to say so, and the alternative is an adopter editing rendered output
    # that `installed()` then reports as drift. One key, because the workflow fallback and
    # the pre-push hook's recovery advice must never name different packages -- they did,
    # and the hook kept telling people to install a distribution that no longer existed.
    fallback_package: str = "vibey-engine"
    # Pin every rendered `pip install <fallback_package>` to the exact version that
    # rendered it. False keeps the historical floating install, so upgrading this
    # package changes nothing in an adopting repository until this is turned on.
    pin_version: bool = False
    # `[install] pin`: an exact release that replaces the resolved one in every rendered
    # pin. For a repository whose own `[project] version` is not on an index yet -- a
    # renumbering -- the pin rendered from it would name a release nobody can install, and
    # floating instead would hand privileged workflows whatever is newest. Unset, the pin
    # resolves exactly as it always has. Only read while `pin_version` is on.
    pin: str | None = None
    # Where THIS repository keeps its own copy of vibey-gh, repository-root-relative.
    # "." is the standalone layout and the default, so nothing changes for an adopter.
    # A monorepo that vendors the tooling points this at the subtree.
    #
    # This is a declared path and deliberately NOT a search. Discovering "the first tracked
    # pyproject.toml declaring name = vibey-gh" reads a pull request's own files: a branch
    # that adds one anywhere in the tree would have the workflow `pip install -e` it, run
    # its build backend with the job's permissions, and hand the provenance gate a tool of
    # the contributor's choosing. A path from configuration cannot be moved by a PR.
    self_source: str = "."
    # Whether `[install] self_source` was written, so `install` copies only a declared value
    # into local git config and never the "." default (#1292).
    self_source_declared: bool = False

    def __post_init__(self) -> None:
        """Cross-field rules neither dataclass can check on its own.

        A branch namespace only reads as safe next to the branches it must never
        collide with, and those live here rather than in `IssueAutomationConfig`.
        """
        _unique_nonempty("install.union_merge_paths", self.union_merge_paths)
        if any(
            Path(value).is_absolute() or ".." in Path(value).parts
            for value in self.union_merge_paths
        ):
            raise ValueError("install.union_merge_paths must be repository-relative paths")
        prefix = self.issue_automation.branch_prefix
        permanent = {self.integration_branch, self.release_branch, "develop", "main"}
        if prefix in permanent or any(prefix.startswith(f"{name}/") for name in permanent):
            raise ValueError(
                f"issue_automation.branch_prefix must not shadow a permanent branch: {prefix!r}"
            )
        patterns = self.protected_paths
        if not isinstance(patterns, tuple) or not all(isinstance(p, str) for p in patterns):
            # A bare TOML string would otherwise be split into one-character globs.
            raise ValueError("merge_train.protected_paths must be a list of strings")
        _unique_nonempty("merge_train.protected_paths", patterns)
        for pattern in patterns:
            if pattern.startswith("/"):
                # CODEOWNERS anchors a pattern with `/`; a pull request's listed paths never
                # start with one, so this glob would match nothing and protect nothing.
                raise ValueError(
                    "merge_train.protected_paths entries are repository-root relative,"
                    f" without a leading '/': {pattern!r}"
                )

    @property
    def header(self) -> str:
        """The fingerprint as it appears at the top of a source file."""
        return f"# {self.text}"

    @property
    def trailer_key(self) -> str:
        return self.trailer.split(":", 1)[0].strip() or DEFAULT_TRAILER_KEY


# PEP 508 names a distribution: letters, digits, and `-`/`_`/`.` between them.
_DISTRIBUTION_RE = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?$")


def _fallback_package(raw: object) -> str:
    """A distribution name, validated because it is rendered into a shell command.

    This string lands inside `python -m pip install --quiet <value>` in a generated
    workflow and inside the pre-push hook's recovery advice. A PEP 508 name cannot carry
    a space, a quote, a semicolon or a slash, so requiring one keeps the rendered line a
    single argument by construction rather than by escaping it afterwards. An extras
    suffix is refused for the same reason `pin_version` appends its own `==`: this is the
    distribution, and the renderers decorate it.
    """
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("install.fallback_package must be a non-empty string")
    value = raw.strip()
    if not _DISTRIBUTION_RE.match(value):
        raise ValueError(f"install.fallback_package must be a PEP 508 distribution name: {value!r}")
    return value


# Five fields of digits, `*`, `/`, `,` and `-`: everything a cron needs and nothing that
# could close the rendered YAML string it is written into.
_CRON_RE = re.compile(r"^[0-9*/,-]+( [0-9*/,-]+){4}$")


def _schedules(raw: object) -> tuple[str, ...]:
    """`[promotion] schedules`: a list of five-field cron expressions, rendered into the
    promotion workflow's `on.schedule`. An empty list leaves it following the train alone."""
    crons: list[str] = []
    for item in list(raw) if isinstance(raw, (list, tuple)) else [raw]:
        if not isinstance(item, str) or not _CRON_RE.match(item):
            raise ValueError(f"promotion.schedules entries must be five-field crons: {item!r}")
        crons.append(item)
    return tuple(dict.fromkeys(crons))


_RELEASE_RE = re.compile(r"^[0-9]+(\.[0-9]+)*$")


def _install_pin(raw: object, pin_version: object) -> str | None:
    """`[install] pin`: a PEP 440 release segment (`4.6.0`), or absent.

    Validated because it is rendered into `pip install "<package>==<pin>"` in a generated
    workflow: digits and dots cannot carry a quote, a space or a second requirement, and
    an operator who means an exact pin cannot be handed a range or a pre-release by a typo.
    Set without `pin_version = true` it would do nothing, so that is refused rather than
    silently ignored. Module-level beside the other `[install]` readers, which the loader
    calls by name (ADR-0016 has not converged this module yet)."""
    if raw is None:
        return None
    if not isinstance(raw, str) or not _RELEASE_RE.match(raw):
        raise ValueError(f"install.pin must be an exact release such as 4.6.0: {raw!r}")
    if pin_version is not True:
        raise ValueError("install.pin needs install.pin_version = true; it pins nothing alone")
    return raw


def _max_major(raw: object) -> int | None:
    """`[version] max_major`: a non-negative integer, or absent. A bool is refused although
    it is an int in Python: `max_major = true` is a mistake, not a ceiling of one."""
    if raw is None:
        return None
    if isinstance(raw, bool) or not isinstance(raw, int) or raw < 0:
        raise ValueError(f"version.max_major must be a non-negative integer: {raw!r}")
    return raw


def _regenerate(raw: object) -> tuple[tuple[str, ...], ...]:
    """`[version] regenerate`: a list of argv lists, each a non-empty list of strings.

    An argv, not a shell line, because it runs inside the job that holds the push token:
    nothing in it is interpreted, so a value can never smuggle in a second command.
    """
    commands: list[tuple[str, ...]] = []
    # A bare string is one malformed entry, refused by the same check as any other.
    for argv in raw if isinstance(raw, (list, tuple)) else [raw]:
        if (
            not isinstance(argv, (list, tuple))
            or not argv
            or not all(isinstance(part, str) and part for part in argv)
        ):
            raise ValueError(
                f"version.regenerate entries must be non-empty lists of strings: {argv!r}"
            )
        commands.append(tuple(argv))
    return tuple(commands)


def _self_source(raw: object) -> str:
    """A repository-relative directory, and nothing that can escape the tree.

    Absolute paths and `..` are rejected rather than normalised: this value decides what
    a workflow installs and a hook executes, so "probably fine after cleanup" is not a
    standard it gets held to.
    """
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("install.self_source must be a non-empty string")
    value = raw.strip()
    if value == ".":
        return value
    pure = PurePosixPath(value)
    if pure.is_absolute() or ".." in pure.parts or value.startswith("~"):
        raise ValueError(
            f"install.self_source must be a relative path inside the repository: {value!r}"
        )
    return pure.as_posix()


def find_root(start: Path | None = None) -> Path:
    """The project root: the nearest directory that declares one, else where `.git` lives.

    A repository used to be a project, so `.git` was the only marker needed. A monorepo
    breaks that: `src/vibey_tools/gh` is a project -- its own distribution, its own version
    line, its own fingerprint globs -- inside a repository whose root belongs to something
    else. Walking straight past it to `.git` loaded the WRONG configuration, silently, and
    every path in it then resolved against the wrong tree.

    So a directory that carries its own `.vibey-gh.toml` stops the walk. That is already
    the thing which says "a vibey-gh project lives here", it needs no new marker file, and
    it leaves the standalone case exactly as it was -- there, the config sits at the git
    root and both rules give the same answer.
    """
    here = (start or Path.cwd()).resolve()
    for candidate in (here, *here.parents):
        if (candidate / CONFIG_NAME).is_file():
            return candidate
    for candidate in (here, *here.parents):
        if (candidate / ".git").exists():
            return candidate
    return here


def _social_signals(raw: TomlTable) -> SocialSignalsConfig:
    cfg = SocialSignalsConfig(
        enabled=bool(raw.get("enabled", False)),
        heading=str(raw.get("heading", "Real people, real words")),
        max_attestation_age_days=int(raw.get("max_attestation_age_days", 365)),
        entries=tuple(
            SocialSignalEntry(
                kind=str(e.get("kind", "")),
                agent=str(e.get("agent", "")),
                source=str(e.get("source", "")),
                human_attested=bool(e.get("human_attested", False)),
                attested_on=str(e.get("attested_on", "")),
                revoked=bool(e.get("revoked", False)),
                quote=str(e.get("quote", "")),
                role=str(e.get("role", "")),
                org=str(e.get("org", "")),
                date=str(e.get("date", "")),
                value=str(e.get("value", "")),
            )
            for e in raw.get("entries", [])
        ),
    )
    cfg.validate()
    return cfg


def _workflow_names(raw: TomlTable) -> WorkflowNamesConfig:
    defaults = WorkflowNamesConfig()
    return WorkflowNamesConfig(
        **{
            f.name: str(raw.get(f.name, getattr(defaults, f.name)))
            for f in dataclasses.fields(WorkflowNamesConfig)
        }
    )


def _runners(table: TomlTable) -> RunnersConfig:
    """`[runners]`, every key defaulting to the dataclass's own value.

    A module function rather than a method: it is the loader's parsing step for one table,
    the same shape as `_workflow_names` and `_social_signals` beside it.
    """
    defaults = RunnersConfig()
    return RunnersConfig(
        **{
            field.name: table.get(field.name, getattr(defaults, field.name))
            for field in dataclasses.fields(RunnersConfig)
        }
    )


def load_config(root: Path | None = None, config: Path | None = None) -> GhConfig:
    """This repository's configuration, or an alternate one describing a second
    distribution that the same repository publishes.

    `config` changes the CONFIGURATION, never the root. A monorepo publishes several
    distributions from one tree, and one `.vibey-gh.toml` cannot express several version
    lines — but every path a config names (`[version] files`, `content_paths`,
    `code_paths`) is resolved against the repository root, and the version deriver asks
    git about them with `git show <rev>:<path>`, which only ever resolves from the top of
    the tree. So the alternate file lives beside the primary one and keeps writing
    repository-root-relative paths; pointing the root at a subdirectory instead would
    silently read the wrong pyproject.
    """
    root = find_root(root)
    path = config if config is not None else root / CONFIG_NAME
    if not path.is_absolute():
        path = root / path
    data: TomlTable = {}
    if path.is_file():
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    elif config is not None:
        raise FileNotFoundError(f"no such configuration: {path}")

    fp = data.get("fingerprint", {})
    ver = data.get("version", {})
    br = data.get("branches", {})
    tr = data.get("merge_train", {})
    protected = tr.get("protected_paths", ())
    inst = data.get("install", {})
    auto = data.get("pr_automation", {})
    approval = data.get("unattended_approval", {})
    observability = auto.get("observability", {})
    fallback = auto.get("fallback", {})
    issues = data.get("issue_automation", {})
    realigning = data.get("realign", {})
    syncing = data.get("branch_sync", {})
    resting = data.get("sabbath", {})
    granted = data.get("autonomy", {})
    talking = data.get("conversation", {})
    release = data.get("github_release", {})
    yanking = data.get("yank", {})
    rulesets_data = data.get("rulesets", {})
    profile = data.get("repository_profile", {})
    skip_markers = data.get("skip_markers", {})
    branch_health = data.get("branch_health", {})
    documentation = data.get("documentation", {})
    marketplace = data.get("marketplace", {})
    platform = data.get("platform", {})
    automation = PrAutomationConfig(
        enabled=auto.get("enabled", True),
        scan_workflows=tuple(auto.get("scan_workflows", DEFAULT_SCAN_WORKFLOWS)),
        ignored_checks=tuple(auto.get("ignored_checks", DEFAULT_IGNORED_CHECKS)),
        max_repair_attempts=auto.get("max_repair_attempts", 3),
        model=auto.get("model", "claude-sonnet-5"),
        review_untrusted_authors=auto.get("review_untrusted_authors", True),
        repair_untrusted_authors=auto.get("repair_untrusted_authors", True),
        replace_fork_prs=auto.get("replace_fork_prs", True),
        retain_schedule_backstop=auto.get("retain_schedule_backstop", True),
        normalise_commit_subjects=auto.get("normalise_commit_subjects", True),
        paid_review=auto.get("paid_review", False),
        paid_repair=auto.get("paid_repair", False),
        paid_conflict_resolution=auto.get("paid_conflict_resolution", False),
        plugin_marketplaces=tuple(auto.get("plugin_marketplaces", ())),
        plugins=tuple(auto.get("plugins", ())),
        observability=PrAutomationObservabilityConfig(
            sanitized_progress=observability.get("sanitized_progress", True),
            archive_execution_file=observability.get("archive_execution_file", True),
            allow_private_full_output=observability.get("allow_private_full_output", False),
        ),
        fallback=PrAutomationFallbackConfig(
            enabled=fallback.get("enabled", True),
            runner_label=fallback.get("runner_label", "vibey-local"),
            runs_on=fallback.get("runs_on", ""),
            model=fallback.get("model", "gpt-oss:20b"),
            base_url=fallback.get("base_url", "http://127.0.0.1:11434"),
            trusted_only=fallback.get("trusted_only", True),
            max_diff_chars=fallback.get("max_diff_chars", 60000),
            max_document_chars=fallback.get("max_document_chars", 120000),
            timeout_seconds=fallback.get("timeout_seconds", 600),
            job_timeout_minutes=fallback.get("job_timeout_minutes", 325),
            heartbeat_ref=fallback.get("heartbeat_ref", "refs/vibey-gh/sovereign-heartbeat"),
            heartbeat_max_age_minutes=fallback.get("heartbeat_max_age_minutes", 15),
            context_paths=tuple(fallback.get("context_paths", ("README.md", "docs/index.md"))),
            context_window=fallback.get("context_window", 65536),
            reasoning_reserve_tokens=fallback.get(
                "reasoning_reserve_tokens", PrAutomationFallbackConfig.reasoning_reserve_tokens
            ),
            chars_per_token=fallback.get("chars_per_token", 3),
            think=fallback.get("think", ""),
            max_chunks=fallback.get("max_chunks", 6),
            split_added_hunks=fallback.get("split_added_hunks", True),
            retries=fallback.get("retries", 1),
            retry_backoff_seconds=fallback.get("retry_backoff_seconds", 30),
            prompt_tokens_per_second=fallback.get(
                "prompt_tokens_per_second", PrAutomationFallbackConfig.prompt_tokens_per_second
            ),
            output_tokens_per_second=fallback.get(
                "output_tokens_per_second", PrAutomationFallbackConfig.output_tokens_per_second
            ),
            slot_wait_seconds=fallback.get(
                "slot_wait_seconds", PrAutomationFallbackConfig.slot_wait_seconds
            ),
            source_context=fallback.get("source_context", False),
            max_source_chars=fallback.get("max_source_chars", 60000),
            max_source_files=fallback.get("max_source_files", 30),
            max_source_file_bytes=fallback.get("max_source_file_bytes", 1000000),
            source_exclude=tuple(
                fallback.get("source_exclude", PrAutomationFallbackConfig.source_exclude)
            ),
        ),
        review_canary=ReviewCanaryConfig.from_table(auto.get("review_canary", {})),
        sovereign_repair=PrAutomationSovereignRepairConfig.from_table(
            auto.get("sovereign_repair", {})
        ),
        pr_af=PrAfConfig.from_table(auto.get("pr_af", {})),
    )
    return GhConfig(
        root=root,
        text=fp.get("text", DEFAULT_TEXT),
        superseded_texts=tuple(fp.get("superseded_texts", DEFAULT_SUPERSEDED_TEXTS)),
        trailer=fp.get("trailer", DEFAULT_TRAILER),
        sources=tuple(fp.get("sources", DEFAULT_SOURCES)),
        version_files=tuple(ver.get("files", ())),
        content_paths=tuple(ver.get("content_paths", ())),
        code_paths=tuple(ver.get("code_paths", ("src/",))),
        max_major=_max_major(ver.get("max_major")),
        version_regenerate=_regenerate(ver.get("regenerate", ())),
        promotion_schedules=_schedules(data.get("promotion", {}).get("schedules", ("17 8 * * 1",))),
        managed_workflows=(tuple(inst["workflows"]) if "workflows" in inst else None),
        union_merge_paths=tuple(inst.get("union_merge_paths", DEFAULT_UNION_MERGE_PATHS)),
        fallback_package=_fallback_package(inst.get("fallback_package", "vibey-engine")),
        pin_version=inst.get("pin_version", False),
        pin=_install_pin(inst.get("pin"), inst.get("pin_version", False)),
        self_source=_self_source(inst.get("self_source", ".")),
        self_source_declared="self_source" in inst,
        integration_branch=br.get("integration", "develop"),
        release_branch=br.get("release", "main"),
        owner=tr.get("owner", ""),
        trusted_authors=tuple(tr.get("trusted_authors", ())),
        restack_conflicts=bool(tr.get("restack_conflicts", True)),
        # A list becomes the tuple the field holds; anything else -- a bare string above
        # all, which `tuple()` would split into one-character globs -- reaches
        # `GhConfig.__post_init__` as it is, and is refused there.
        protected_paths=tuple(protected) if isinstance(protected, list) else protected,
        ai=AiConfig(
            base_url=data.get("ai", {}).get("base_url", ""),
            auth_secret=data.get("ai", {}).get("auth_secret", AiConfig.auth_secret),
            auth=data.get("ai", {}).get("auth", AiConfig.auth),
        ),
        pr_automation=automation,
        unattended_approval=UnattendedApprovalConfig(
            enabled=approval.get("enabled", False),
            branches=tuple(approval.get("branches", ())),
            authors=tuple(approval.get("authors", ())),
            forbidden_paths=tuple(approval.get("forbidden_paths", DEFAULT_APPROVAL_FORBIDDEN)),
            require_all_gates=approval.get("require_all_gates", True),
            switch_variable=approval.get(
                "switch_variable", UnattendedApprovalConfig.switch_variable
            ),
            switch_value=approval.get("switch_value", UnattendedApprovalConfig.switch_value),
            live_switch_required=approval.get(
                "live_switch_required", UnattendedApprovalConfig.live_switch_required
            ),
            lanes=tuple(
                ApprovalLaneConfig(
                    name=str(lane.get("name", "")),
                    branch=str(lane.get("branch", "")),
                    accept_draft=lane.get("accept_draft", False),
                    tiers=tuple(
                        ApprovalTierConfig(
                            name=str(tier.get("name", "")),
                            paths=tuple(tier.get("paths", ())),
                            max_files=tier.get("max_files", 0),
                            paired_tests=tuple(tier.get("paired_tests", ())),
                        )
                        for tier in lane.get("tiers", ())
                    ),
                )
                for lane in approval.get("lanes", ())
            ),
        ),
        issue_automation=IssueAutomationConfig(
            enabled=issues.get("enabled", True),
            model=issues.get("model", "claude-sonnet-5"),
            max_attempts=issues.get("max_attempts", 2),
            max_turns=issues.get("max_turns", 200),
            branch_prefix=issues.get("branch_prefix", "vibey-gh/issue"),
            base_branch=issues.get("base_branch", ""),
            solve_untrusted_authors=issues.get("solve_untrusted_authors", False),
            required_label=issues.get("required_label", SOLVE_LABEL),
            trigger_labels=tuple(issues.get("trigger_labels", ())),
            ignored_labels=tuple(issues.get("ignored_labels", DEFAULT_IGNORED_ISSUE_LABELS)),
            open_pull_request=issues.get("open_pull_request", True),
            draft_pull_request=issues.get("draft_pull_request", True),
            retain_schedule_backstop=issues.get("retain_schedule_backstop", True),
            fallback_enabled=issues.get("fallback_enabled", True),
        ),
        conversation=ConversationConfig(
            enabled=talking.get("enabled", True),
            trigger=talking.get("trigger", ConversationConfig().trigger),
            legacy_triggers=tuple(
                talking.get("legacy_triggers", ConversationConfig().legacy_triggers)
            ),
            model=talking.get("model", "claude-sonnet-5"),
            max_interactions=talking.get("max_interactions", 10),
            respond_to_untrusted=talking.get("respond_to_untrusted", False),
            allow_changes=talking.get("allow_changes", True),
            ignore_actors=tuple(talking.get("ignore_actors", ConversationConfig().ignore_actors)),
        ),
        branch_sync=BranchSyncConfig(
            enabled=syncing.get("enabled", True),
            update_contributor_branches=syncing.get("update_contributor_branches", True),
            max_self_heals=syncing.get("max_self_heals", 2),
        ),
        sabbath=SabbathConfig(
            **{
                field.name: resting[field.name]
                for field in dataclasses.fields(SabbathConfig)
                if field.name in resting
            }
        ),
        autonomy=AutonomyConfig(
            standing_grant=granted.get("standing_grant", False),
            operator_role=granted.get("operator_role", ""),
            scope=tuple(granted.get("scope", ())),
            never=tuple(granted.get("never", ())),
        ),
        realign=RealignConfig(
            reconcile_branches=realigning.get("reconcile_branches", True),
            automation_prefixes=tuple(
                realigning.get("automation_prefixes", RealignConfig().automation_prefixes)
            ),
            close_duplicates=realigning.get("close_duplicates", True),
            delete_duplicate_branches=realigning.get("delete_duplicate_branches", True),
            notify_contributor_branches=realigning.get("notify_contributor_branches", True),
        ),
        social_signals=_social_signals(data.get("social_signals", {})),
        announce=AnnounceConfig.from_table(data.get("announce", {})),
        estimate=EstimateConfig.from_table(data.get("estimate", {})),
        local_models=LocalModelsConfig.from_table(data.get("local_models", {})),
        runners=_runners(data.get("runners", {})),
        workflow_names=_workflow_names(data.get("workflow_names", {})),
        tidy=TidyConfig(
            enabled=data.get("tidy", {}).get("enabled", True),
            keep_branches=tuple(data.get("tidy", {}).get("keep_branches", ())),
            trust_forge_deletions=data.get("tidy", {}).get("trust_forge_deletions", True),
            fail_check=data.get("tidy", {}).get("fail_check", False),
        ),
        platform=PlatformConfig(
            kind=platform.get("kind", PlatformConfig.kind),
            host=platform.get("host", PlatformConfig.host),
            repository=platform.get("repository", PlatformConfig.repository),
            token_env=platform.get("token_env", PlatformConfig.token_env),
        ),
        yank=YankConfig(
            pypi=yanking.get("pypi", False),
            testpypi=yanking.get("testpypi", False),
            keep=yanking.get("keep", 0),
            governance_paths=tuple(
                yanking.get(
                    "governance_paths",
                    YankConfig.governance_paths,
                )
            ),
        ),
        github_release=GithubReleaseConfig(
            enabled=release.get("enabled", True),
            tag_prefix=release.get("tag_prefix", "v"),
            generate_notes=release.get("generate_notes", True),
            require_new_version=release.get("require_new_version", False),
        ),
        rulesets=RulesetsConfig(
            enabled=rulesets_data.get("enabled", True),
            integration=_ruleset(
                rulesets_data.get("integration", {}), DEFAULT_INTEGRATION_RULESET_CHECKS, 0
            ),
            release=_ruleset(
                rulesets_data.get("release", {}), DEFAULT_RELEASE_RULESET_CHECKS, 1, "REBASE"
            ),
        ),
        repository_profile=RepositoryProfileConfig(
            enabled=profile.get("enabled", True),
            description=profile.get("description", ""),
            topics=tuple(profile.get("topics", RepositoryProfileConfig().topics)),
            has_issues=profile.get("has_issues", True),
            has_projects=profile.get("has_projects", True),
            has_wiki=profile.get("has_wiki", False),
            has_discussions=profile.get("has_discussions", True),
            allow_squash_merge=profile.get("allow_squash_merge", True),
            allow_merge_commit=profile.get("allow_merge_commit", False),
            allow_rebase_merge=profile.get("allow_rebase_merge", True),
            allow_auto_merge=profile.get("allow_auto_merge", True),
            delete_branch_on_merge=profile.get("delete_branch_on_merge", False),
            web_commit_signoff_required=profile.get("web_commit_signoff_required", True),
            vulnerability_alerts=profile.get("vulnerability_alerts", True),
            automated_security_fixes=profile.get("automated_security_fixes", True),
            squash_merge_commit_title=profile.get("squash_merge_commit_title", ""),
            squash_merge_commit_message=profile.get("squash_merge_commit_message", ""),
            fail_check=profile.get("fail_check", False),
        ),
        skip_markers=SkipMarkersConfig(
            enabled=skip_markers.get("enabled", True),
            exempt_authors=tuple(skip_markers.get("exempt_authors", ())),
        ),
        changelog=ChangelogConfig.from_table(data.get("changelog", {})),
        advisories=AdvisoriesConfig.from_table(data.get("advisories", {})),
        forge_retry=ForgeRetryConfig.from_table(data.get("forge_retry", {})),
        branch_health=BranchHealthConfig.from_table(branch_health),
        pin_actions=PinActionsConfig.from_table(data.get("pin_actions", {})),
        documentation=DocumentationConfig(
            enabled=documentation.get("enabled", True),
            ai_maintenance=documentation.get("ai_maintenance", True),
            model=documentation.get("model", "claude-sonnet-5"),
            required_files=tuple(documentation.get("required_files", DEFAULT_DOCUMENTATION_FILES)),
            require_roadmap=documentation.get("require_roadmap", True),
            production_label=documentation.get("production_label", "Production"),
            preview_label=documentation.get("preview_label", "Preview"),
            production_indexing=documentation.get("production_indexing", True),
            preview_indexing=documentation.get("preview_indexing", False),
            generate_robots=documentation.get("generate_robots", True),
            generate_sitemap_index=documentation.get("generate_sitemap_index", True),
            generate_llms_txt=documentation.get("generate_llms_txt", True),
            generate_llms_full_txt=documentation.get("generate_llms_full_txt", True),
            generate_json_ld=documentation.get("generate_json_ld", True),
            generate_book=documentation.get("generate_book", False),
            generate_paper=documentation.get("generate_paper", False),
            paper_gate=documentation.get("paper_gate", ""),
            math=documentation.get("math", False),
            bottom_nav=documentation.get("bottom_nav", True),
            author_name=documentation.get("author_name", "Adam Matthew Steinberger"),
            author_url=documentation.get(
                "author_url", "https://vibewithadam.matthewsteinberger.com"
            ),
            author_email=documentation.get("author_email", ""),
            author_affiliation=documentation.get("author_affiliation", ""),
            readme_sections=tuple(documentation.get("readme_sections", ())),
            automation_doc=documentation.get("automation_doc", DEFAULT_AUTOMATION_DOC),
            # The former names are still read. They described a file this no longer points
            # at, but an adopter's config predates the rename and should not break on it.
            automation_doc_sections=tuple(
                documentation.get(
                    "automation_doc_sections", documentation.get("github_readme_sections", ())
                )
            ),
            automation_doc_min_words=documentation.get(
                "automation_doc_min_words", documentation.get("github_readme_min_words", 0)
            ),
            mermaid_terms=tuple(documentation.get("mermaid_terms", ())),
            mermaid_min_edges=documentation.get("mermaid_min_edges", 0),
            require_provenance=documentation.get("require_provenance", False),
            provenance_files=tuple(
                documentation.get("provenance_files", ("README.md", "docs/index.md"))
            ),
            google_analytics_id=documentation.get("google_analytics_id", ""),
            cookie_consent=documentation.get("cookie_consent", True),
            favicon=documentation.get("favicon", "📘"),
            og_image=documentation.get("og_image", ""),
            twitter_site=documentation.get("twitter_site", ""),
            twitter_creator=documentation.get("twitter_creator", ""),
            keywords=tuple(documentation.get("keywords", ())),
            author=documentation.get("author", ""),
            theme_color=documentation.get("theme_color", "#080b14"),
            locale=documentation.get("locale", "en_US"),
            google_site_verification=documentation.get("google_site_verification", ""),
            site_root_files=tuple(documentation.get("site_root_files", ())),
            site_requirements=tuple(documentation.get("site_requirements", ())),
            governance_source=documentation.get("governance_source", ""),
            corpus_index=documentation.get("corpus_index", "corpus-index.json"),
            site_requirements_file=documentation.get(
                "site_requirements_file", DocumentationConfig.site_requirements_file
            ),
            properdocs_version=documentation.get(
                "properdocs_version", DocumentationConfig.properdocs_version
            ),
            funding_bitcoin=documentation.get("funding_bitcoin", ""),
            funding_monero=documentation.get("funding_monero", ""),
            funding_ethereum=documentation.get("funding_ethereum", ""),
            funding_label=documentation.get("funding_label", "Support this work"),
        ),
        marketplace=MarketplaceConfig(
            name=marketplace.get("name", ""),
            members=tuple(marketplace.get("members", ())),
            description=marketplace.get("description", ""),
            packaged=marketplace.get("packaged", ""),
        ),
    )


def normalise_actor(login: str) -> str:
    """`app/claude` and `claude[bot]` are the same account spelled two ways.

    `gh` reports a bot author with the `app/` prefix; the rest of GitHub writes `[bot]`.
    A literal allow-list matches whichever spelling it happens to contain and silently
    distrusts the other — which once caused an automation to quarantine its own pull
    request as an outside contribution.
    """
    login = login.removeprefix("app/")
    return login.removesuffix("[bot]")
