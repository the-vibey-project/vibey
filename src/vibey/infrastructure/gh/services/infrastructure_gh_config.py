# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import dataclasses
import math
import re
import tomllib
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, Any

from vibey.infrastructure.gh.models.branch_sync_config import BranchSyncConfig
from vibey.infrastructure.gh.models.forge_kind import ForgeKind
from vibey.infrastructure.gh.models.github_release_config import GithubReleaseConfig
from vibey.infrastructure.gh.models.local_models_config import LocalModelsConfig
from vibey.infrastructure.gh.models.pr_automation_observability_config import (
    PrAutomationObservabilityConfig,
)
from vibey.infrastructure.gh.models.social_signal_entry import SocialSignalEntry
from vibey.infrastructure.gh.models.tidy_config import TidyConfig
from vibey.infrastructure.gh.models.workflow_names_config import WorkflowNamesConfig
from vibey.infrastructure.gh.models.yank_config import YankConfig
from vibey.infrastructure.gh.services.interfaces.infrastructure_gh_config_interface import (
    InfrastructureGhConfigInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.gh_config import GhConfig
    from vibey.infrastructure.gh.models.merge_queue_config import MergeQueueConfig
    from vibey.infrastructure.gh.services.ruleset_config import RulesetConfig
    from vibey.infrastructure.gh.services.runners_config import RunnersConfig
    from vibey.infrastructure.gh.services.social_signals_config import SocialSignalsConfig

type TomlTable = dict[str, Any]  # Any: what tomllib.loads returns; each reader checks its values


class InfrastructureGhConfig(InfrastructureGhConfigInterface):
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

    CONFIG_NAME = ".vibey-gh.toml"

    @staticmethod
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

    DEFAULT_SCAN_WORKFLOWS = (
        "CI",
        "Provenance",
        "CodeQL",
        "Docs",
        "Conventional Commits",
    )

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

    IDLESS_BYPASS_ACTOR_TYPES = ("OrganizationAdmin", "DeployKey")

    DEFAULT_RULESET_BYPASS_ACTORS = ("RepositoryRole:5",)

    RULESET_MERGE_METHODS = ("merge", "squash", "rebase")

    SQUASH_TITLE_SOURCES = ("PR_TITLE", "COMMIT_OR_PR_TITLE")

    SQUASH_MESSAGE_SOURCES = ("PR_BODY", "COMMIT_MESSAGES", "BLANK")

    SKIP_MARKERS = ("[skip ci]", "[ci skip]", "[no ci]", "[skip actions]", "[actions skip]")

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

    SECRET_NAME_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

    DEFAULT_AUTOMATION_DOC = ".github/AUTOMATION.md"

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

    ADAPTED_PLATFORM_KINDS = ("github", "gitlab", "forgejo", "bitbucket")
    # 8.b's paid defaults: `[platform] kind = "paid"` declares a paid forge without naming
    # which, and that is always GitHub. vibey keeps its own copy in
    # `vibey.domain.engine.services.paid_defaults` (the gh context may not import the engine
    # context, ADR-0115). The default kind stays forgejo (8.a): a paid default is never a
    # default over sovereign.
    PAID_PLATFORM_KIND = "paid"
    PAID_DEFAULT_PLATFORM_KIND = ForgeKind.GITHUB.value

    _HOST_RE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?(?::[0-9]{1,5})?")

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

    @staticmethod
    def _unique_nonempty(name: str, values: tuple[str, ...]) -> None:
        if any(not value.strip() for value in values):
            raise ValueError(f"{name} entries must be non-empty")
        if len(set(values)) != len(values):
            raise ValueError(f"{name} entries must be unique")

    @staticmethod
    def _real(value: object) -> bool:
        """A finite int or float, never a bool -- TOML hands each through unchanged.

        Module-level because two configuration classes' validations share it and it holds no
        state; it is a predicate, not a behaviour of either."""
        return (
            isinstance(value, int | float) and not isinstance(value, bool) and math.isfinite(value)
        )

    _SOURCE_PATTERN_RE = re.compile(r"[A-Za-z0-9._/*?\[\]-]+")

    _RUNNER_SLUG_RE = re.compile(r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$")

    _RUNNER_LABEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")

    _OLLAMA_MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*(:[A-Za-z0-9._-]+)?$")

    _RUNNER_PREFIX_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.-]*$")

    _RUNNER_VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")

    _EGRESS_HOST_RE = re.compile(r"^[a-z0-9*][a-z0-9*.-]*$")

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

    DEFAULT_APPROVAL_FORBIDDEN: tuple[str, ...] = (
        "docs/gh/**",
        ".vibey-gh.toml",
        ".claude/settings.json",
        ".github/**",
        "CODEOWNERS",
    )

    CODEOWNERS_SENTINEL = "@codeowners"

    @staticmethod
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
        if InfrastructureGhConfig.CODEOWNERS_SENTINEL not in authors:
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
            for login in owners if entry == InfrastructureGhConfig.CODEOWNERS_SENTINEL else [entry]:
                if login not in expanded:
                    expanded.append(login)
        return tuple(expanded)

    @staticmethod
    def _merge_queue(section: TomlTable, default_merge_method: str) -> MergeQueueConfig:
        """The declared queue for one branch, defaulting to that branch's own merge style.

        The default is passed in rather than fixed here because the two permanent branches do
        not merge the same way: feature pull requests squash into the integration branch and
        the release branch takes a rebase, so one constant would be wrong for one of them.
        """
        from vibey.infrastructure.gh.models.merge_queue_config import MergeQueueConfig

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

    @staticmethod
    def _ruleset(
        section: TomlTable,
        default_checks: tuple[str, ...],
        default_approvals: int,
        default_merge_method: str = "SQUASH",
    ) -> RulesetConfig:
        from vibey.infrastructure.gh.services.ruleset_config import RulesetConfig

        return RulesetConfig(
            merge_queue=InfrastructureGhConfig._merge_queue(
                section.get("merge_queue", {}), default_merge_method
            ),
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
            bypass_actors=tuple(
                section.get("bypass_actors", InfrastructureGhConfig.DEFAULT_RULESET_BYPASS_ACTORS)
            ),
            allowed_merge_methods=tuple(section.get("allowed_merge_methods", ())),
            minimum_coverage=section.get("minimum_coverage"),
            max_coverage_drop=section.get("max_coverage_drop"),
            absent_rules=InfrastructureGhConfig._rule_types(section.get("absent_rules", ())),
        )

    @staticmethod
    def _rule_types(raw: object) -> tuple[str, ...]:
        """A list of rule type names from TOML. A bare string is refused: `tuple("creation")`
        would silently become eight one-letter rule types."""
        if not isinstance(raw, list | tuple):
            raise TypeError(f"rulesets.absent_rules must be a list of rule types, got {raw!r}")
        return tuple(raw)

    _WALL_CLOCK = re.compile(r"([01]\d|2[0-3]):([0-5]\d)")

    _IANA_ZONE = re.compile(r"[A-Za-z0-9_+\-]+(/[A-Za-z0-9_+\-]+)*")

    DISCORD_CONTENT_LIMIT = 2000

    DEFAULT_ANNOUNCE_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
        ("Added", ("feat",)),
        ("Fixed", ("fix",)),
    )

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

    DEFAULT_ANNOUNCE_NOISE: tuple[str, ...] = (
        r"^Merge (pull request|branch|remote-tracking branch) ",
        r"^chore\(merge\)",
        r"^chore\(release\)",
        r"^chore\(heartbeat\)",
        r"^chore: (resolve merge conflicts|sync with |merge )",
    )

    _ANNOUNCE_TYPE = re.compile(r"^[a-z][a-z0-9-]*$")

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

    _DISCORD_USERNAME_FORBIDDEN = ("discord", "clyde", "@", "#", ":", "```")

    _CHANGELOG_PATH = re.compile(r"^[A-Za-z0-9._/-]+$")

    MERGE_QUEUE_MERGE_METHODS = ("MERGE", "SQUASH", "REBASE")

    MERGE_QUEUE_GROUPING_STRATEGIES = ("ALLGREEN", "HEADGREEN")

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

    _CHANGELOG_TYPE = re.compile(r"[a-z][a-z0-9-]*")

    _RELEASE_PLACEHOLDER = re.compile(r"\{([^{}]*)\}")

    @staticmethod
    def _repository_relative(name: str, value: object) -> str:
        """A repository-relative POSIX path, normalised, or a ValueError naming the key."""
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{name} must be a non-empty repository-relative path")
        path = PurePosixPath(value)
        if path.is_absolute() or ".." in path.parts or "\\" in value:
            raise ValueError(f"{name} must be a repository-relative path: {value!r}")
        return str(path)

    AUDIT_LEVELS = ("low", "moderate", "high", "critical")

    UNAVAILABLE_POLICIES = ("fail", "warn")

    _DISTRIBUTION_RE = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?$")

    @staticmethod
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
        if not InfrastructureGhConfig._DISTRIBUTION_RE.match(value):
            raise ValueError(
                f"install.fallback_package must be a PEP 508 distribution name: {value!r}"
            )
        return value

    _CRON_RE = re.compile(r"^[0-9*/,-]+( [0-9*/,-]+){4}$")

    @staticmethod
    def _schedules(raw: object) -> tuple[str, ...]:
        """`[promotion] schedules`: a list of five-field cron expressions, rendered into the
        promotion workflow's `on.schedule`. An empty list leaves it following the train alone."""
        crons: list[str] = []
        for item in list(raw) if isinstance(raw, (list, tuple)) else [raw]:
            if not isinstance(item, str) or not InfrastructureGhConfig._CRON_RE.match(item):
                raise ValueError(f"promotion.schedules entries must be five-field crons: {item!r}")
            crons.append(item)
        return tuple(dict.fromkeys(crons))

    _RELEASE_RE = re.compile(r"^[0-9]+(\.[0-9]+)*$")

    @staticmethod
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
        if not isinstance(raw, str) or not InfrastructureGhConfig._RELEASE_RE.match(raw):
            raise ValueError(f"install.pin must be an exact release such as 4.6.0: {raw!r}")
        if pin_version is not True:
            raise ValueError("install.pin needs install.pin_version = true; it pins nothing alone")
        return raw

    @staticmethod
    def _max_major(raw: object) -> int | None:
        """`[version] max_major`: a non-negative integer, or absent. A bool is refused although
        it is an int in Python: `max_major = true` is a mistake, not a ceiling of one."""
        if raw is None:
            return None
        if isinstance(raw, bool) or not isinstance(raw, int) or raw < 0:
            raise ValueError(f"version.max_major must be a non-negative integer: {raw!r}")
        return raw

    @staticmethod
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

    @staticmethod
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

    @staticmethod
    def find_root(start: Path | None = None) -> Path:
        """The project root: the nearest directory that declares one, else where `.git` lives.

        A repository used to be a project, so `.git` was the only marker needed. A monorepo
        breaks that: `src/vibey/infrastructure/gh` is a project -- its own distribution, its own version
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
            if (candidate / InfrastructureGhConfig.CONFIG_NAME).is_file():
                return candidate
        for candidate in (here, *here.parents):
            if (candidate / ".git").exists():
                return candidate
        return here

    @staticmethod
    def _social_signals(raw: TomlTable) -> SocialSignalsConfig:
        from vibey.infrastructure.gh.services.social_signals_config import SocialSignalsConfig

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

    @staticmethod
    def _workflow_names(raw: TomlTable) -> WorkflowNamesConfig:
        defaults = WorkflowNamesConfig()
        return WorkflowNamesConfig(
            **{
                f.name: str(raw.get(f.name, getattr(defaults, f.name)))
                for f in dataclasses.fields(WorkflowNamesConfig)
            }
        )

    @staticmethod
    def _runners(table: TomlTable) -> RunnersConfig:
        """`[runners]`, every key defaulting to the dataclass's own value.

        A module function rather than a method: it is the loader's parsing step for one table,
        the same shape as `_workflow_names` and `_social_signals` beside it.
        """
        from vibey.infrastructure.gh.services.runners_config import RunnersConfig

        defaults = RunnersConfig()
        return RunnersConfig(
            **{
                field.name: table.get(field.name, getattr(defaults, field.name))
                for field in dataclasses.fields(RunnersConfig)
            }
        )

    @staticmethod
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
        from vibey.infrastructure.gh.models.advisories_config import AdvisoriesConfig
        from vibey.infrastructure.gh.models.ai_config import AiConfig
        from vibey.infrastructure.gh.models.announce_config import AnnounceConfig
        from vibey.infrastructure.gh.models.approval_lane_config import ApprovalLaneConfig
        from vibey.infrastructure.gh.models.approval_tier_config import ApprovalTierConfig
        from vibey.infrastructure.gh.models.autonomy_config import AutonomyConfig
        from vibey.infrastructure.gh.models.branch_health_config import BranchHealthConfig
        from vibey.infrastructure.gh.models.changelog_config import ChangelogConfig
        from vibey.infrastructure.gh.models.conversation_config import ConversationConfig
        from vibey.infrastructure.gh.models.documentation_config import DocumentationConfig
        from vibey.infrastructure.gh.models.estimate_config import EstimateConfig
        from vibey.infrastructure.gh.models.forge_retry_config import ForgeRetryConfig
        from vibey.infrastructure.gh.models.forgejo_rules_profile import ForgejoRulesProfile
        from vibey.infrastructure.gh.models.gh_config import GhConfig
        from vibey.infrastructure.gh.models.issue_automation_config import IssueAutomationConfig
        from vibey.infrastructure.gh.models.marketplace_config import MarketplaceConfig
        from vibey.infrastructure.gh.models.pin_actions_config import PinActionsConfig
        from vibey.infrastructure.gh.models.pr_automation_config import PrAutomationConfig
        from vibey.infrastructure.gh.models.pr_automation_fallback_config import (
            PrAutomationFallbackConfig,
        )
        from vibey.infrastructure.gh.models.pr_automation_sovereign_repair_config import (
            PrAutomationSovereignRepairConfig,
        )
        from vibey.infrastructure.gh.models.realign_config import RealignConfig
        from vibey.infrastructure.gh.models.review_canary_config import ReviewCanaryConfig
        from vibey.infrastructure.gh.models.rulesets_config import RulesetsConfig
        from vibey.infrastructure.gh.models.sabbath_config import SabbathConfig
        from vibey.infrastructure.gh.models.skip_markers_config import SkipMarkersConfig
        from vibey.infrastructure.gh.models.unattended_approval_config import (
            UnattendedApprovalConfig,
        )
        from vibey.infrastructure.gh.services.platform_config import PlatformConfig
        from vibey.infrastructure.gh.services.repository_profile_config import (
            RepositoryProfileConfig,
        )

        root = InfrastructureGhConfig.find_root(root)
        path = config if config is not None else root / InfrastructureGhConfig.CONFIG_NAME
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
        # Silently ignoring it would swap a repository's declared reviewer (ADR-0121).
        if auto.get("pr_af", {}).get("enabled"):
            raise ValueError(
                "pr_automation.pr_af: pr-af was removed; delete the [pr_automation.pr_af] table"
            )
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
            scan_workflows=tuple(
                auto.get("scan_workflows", InfrastructureGhConfig.DEFAULT_SCAN_WORKFLOWS)
            ),
            ignored_checks=tuple(
                auto.get("ignored_checks", InfrastructureGhConfig.DEFAULT_IGNORED_CHECKS)
            ),
            max_repair_attempts=auto.get("max_repair_attempts", 3),
            model=auto.get("model", "claude-sonnet-5"),
            review_max_turns=auto.get("review_max_turns", 100),
            review_untrusted_authors=auto.get("review_untrusted_authors", True),
            repair_untrusted_authors=auto.get("repair_untrusted_authors", True),
            replace_fork_prs=auto.get("replace_fork_prs", True),
            retain_schedule_backstop=auto.get("retain_schedule_backstop", True),
            normalise_commit_subjects=auto.get("normalise_commit_subjects", True),
            paid_review=auto.get("paid_review", False),
            paid_review_first=auto.get("paid_review_first", False),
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
                route=fallback.get("route", "auto"),
                loop_command=tuple(
                    fallback.get("loop_command", PrAutomationFallbackConfig.loop_command)
                ),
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
        )
        return GhConfig(
            root=root,
            text=fp.get("text", InfrastructureGhConfig.DEFAULT_TEXT),
            superseded_texts=tuple(
                fp.get("superseded_texts", InfrastructureGhConfig.DEFAULT_SUPERSEDED_TEXTS)
            ),
            trailer=fp.get("trailer", InfrastructureGhConfig.DEFAULT_TRAILER),
            sources=tuple(fp.get("sources", InfrastructureGhConfig.DEFAULT_SOURCES)),
            version_files=tuple(ver.get("files", ())),
            content_paths=tuple(ver.get("content_paths", ())),
            code_paths=tuple(ver.get("code_paths", ("src/",))),
            max_major=InfrastructureGhConfig._max_major(ver.get("max_major")),
            version_regenerate=InfrastructureGhConfig._regenerate(ver.get("regenerate", ())),
            promotion_schedules=InfrastructureGhConfig._schedules(
                data.get("promotion", {}).get("schedules", ("17 8 * * 1",))
            ),
            managed_workflows=(tuple(inst["workflows"]) if "workflows" in inst else None),
            union_merge_paths=tuple(
                inst.get("union_merge_paths", InfrastructureGhConfig.DEFAULT_UNION_MERGE_PATHS)
            ),
            fallback_package=InfrastructureGhConfig._fallback_package(
                inst.get("fallback_package", "vibey-engine")
            ),
            pin_version=inst.get("pin_version", False),
            pin=InfrastructureGhConfig._install_pin(
                inst.get("pin"), inst.get("pin_version", False)
            ),
            self_source=InfrastructureGhConfig._self_source(inst.get("self_source", ".")),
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
                forbidden_paths=tuple(
                    approval.get(
                        "forbidden_paths", InfrastructureGhConfig.DEFAULT_APPROVAL_FORBIDDEN
                    )
                ),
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
                required_label=issues.get("required_label", InfrastructureGhConfig.SOLVE_LABEL),
                trigger_labels=tuple(issues.get("trigger_labels", ())),
                ignored_labels=tuple(
                    issues.get(
                        "ignored_labels", InfrastructureGhConfig.DEFAULT_IGNORED_ISSUE_LABELS
                    )
                ),
                open_pull_request=issues.get("open_pull_request", True),
                draft_pull_request=issues.get("draft_pull_request", True),
                retain_schedule_backstop=issues.get("retain_schedule_backstop", True),
                fallback_enabled=issues.get("fallback_enabled", True),
            ),
            conversation=ConversationConfig(
                enabled=talking.get("enabled", True),
                trigger=talking.get("trigger", ConversationConfig().trigger),
                # A repository that names a legacy handle as its trigger must still load:
                # only the *default* legacy list gives way to it, a declared one may not repeat it.
                legacy_triggers=tuple(
                    talking.get(
                        "legacy_triggers",
                        (
                            handle
                            for handle in ConversationConfig().legacy_triggers
                            if handle != talking.get("trigger")
                        ),
                    )
                ),
                machine_label=talking.get("machine_label", ConversationConfig().machine_label),
                model=talking.get("model", "claude-sonnet-5"),
                max_interactions=talking.get("max_interactions", 10),
                respond_to_untrusted=talking.get("respond_to_untrusted", False),
                allow_changes=talking.get("allow_changes", True),
                ignore_actors=tuple(
                    talking.get("ignore_actors", ConversationConfig().ignore_actors)
                ),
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
            social_signals=InfrastructureGhConfig._social_signals(data.get("social_signals", {})),
            announce=AnnounceConfig.from_table(data.get("announce", {})),
            estimate=EstimateConfig.from_table(data.get("estimate", {})),
            measurement_log=str(data.get("measure", {}).get("log", GhConfig.measurement_log)),
            local_models=LocalModelsConfig.from_table(data.get("local_models", {})),
            runners=InfrastructureGhConfig._runners(data.get("runners", {})),
            workflow_names=InfrastructureGhConfig._workflow_names(data.get("workflow_names", {})),
            tidy=TidyConfig(
                enabled=data.get("tidy", {}).get("enabled", True),
                keep_branches=tuple(data.get("tidy", {}).get("keep_branches", ())),
                trust_forge_deletions=data.get("tidy", {}).get("trust_forge_deletions", True),
                fail_check=data.get("tidy", {}).get("fail_check", False),
            ),
            platform=PlatformConfig(
                kind=platform.get("kind", PlatformConfig.kind),
                declared="kind" in platform,
                host=platform.get("host", PlatformConfig.host),
                repository=platform.get("repository", PlatformConfig.repository),
                token_env=platform.get("token_env", PlatformConfig.token_env),
                hosted_origin_hosts=tuple(
                    platform.get("hosted_origin_hosts", PlatformConfig.hosted_origin_hosts)
                ),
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
                forgejo=ForgejoRulesProfile.from_table(rulesets_data.get("forgejo", {})),
                integration=InfrastructureGhConfig._ruleset(
                    rulesets_data.get("integration", {}),
                    InfrastructureGhConfig.DEFAULT_INTEGRATION_RULESET_CHECKS,
                    0,
                ),
                release=InfrastructureGhConfig._ruleset(
                    rulesets_data.get("release", {}),
                    InfrastructureGhConfig.DEFAULT_RELEASE_RULESET_CHECKS,
                    1,
                    "REBASE",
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
                required_files=tuple(
                    documentation.get(
                        "required_files", InfrastructureGhConfig.DEFAULT_DOCUMENTATION_FILES
                    )
                ),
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
                automation_doc=documentation.get(
                    "automation_doc", InfrastructureGhConfig.DEFAULT_AUTOMATION_DOC
                ),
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

    @staticmethod
    def normalise_actor(login: str) -> str:
        """`app/claude` and `claude[bot]` are the same account spelled two ways.

        `gh` reports a bot author with the `app/` prefix; the rest of GitHub writes `[bot]`.
        A literal allow-list matches whichever spelling it happens to contain and silently
        distrusts the other — which once caused an automation to quarantine its own pull
        request as an outside contribution.
        """
        login = login.removeprefix("app/")
        return login.removesuffix("[bot]")
