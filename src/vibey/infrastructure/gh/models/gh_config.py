# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from vibey.infrastructure.gh.models.advisories_config import AdvisoriesConfig
from vibey.infrastructure.gh.models.ai_config import AiConfig
from vibey.infrastructure.gh.models.announce_config import AnnounceConfig
from vibey.infrastructure.gh.models.autonomy_config import AutonomyConfig
from vibey.infrastructure.gh.models.branch_health_config import BranchHealthConfig
from vibey.infrastructure.gh.models.branch_sync_config import BranchSyncConfig
from vibey.infrastructure.gh.models.changelog_config import ChangelogConfig
from vibey.infrastructure.gh.models.conversation_config import ConversationConfig
from vibey.infrastructure.gh.models.documentation_config import DocumentationConfig
from vibey.infrastructure.gh.models.estimate_config import EstimateConfig
from vibey.infrastructure.gh.models.forge_retry_config import ForgeRetryConfig
from vibey.infrastructure.gh.models.github_release_config import GithubReleaseConfig
from vibey.infrastructure.gh.models.issue_automation_config import IssueAutomationConfig
from vibey.infrastructure.gh.models.local_models_config import LocalModelsConfig
from vibey.infrastructure.gh.models.marketplace_config import MarketplaceConfig
from vibey.infrastructure.gh.models.pin_actions_config import PinActionsConfig
from vibey.infrastructure.gh.models.pr_automation_config import PrAutomationConfig
from vibey.infrastructure.gh.models.realign_config import RealignConfig
from vibey.infrastructure.gh.models.rulesets_config import RulesetsConfig
from vibey.infrastructure.gh.models.sabbath_config import SabbathConfig
from vibey.infrastructure.gh.models.skip_markers_config import SkipMarkersConfig
from vibey.infrastructure.gh.models.tidy_config import TidyConfig
from vibey.infrastructure.gh.models.unattended_approval_config import UnattendedApprovalConfig
from vibey.infrastructure.gh.models.workflow_names_config import WorkflowNamesConfig
from vibey.infrastructure.gh.models.yank_config import YankConfig
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.platform_config import PlatformConfig
from vibey.infrastructure.gh.services.repository_profile_config import RepositoryProfileConfig
from vibey.infrastructure.gh.services.runners_config import RunnersConfig
from vibey.infrastructure.gh.services.social_signals_config import SocialSignalsConfig


@dataclass(frozen=True)
class GhConfig:
    root: Path
    text: str = InfrastructureGhConfig.DEFAULT_TEXT
    superseded_texts: tuple[str, ...] = InfrastructureGhConfig.DEFAULT_SUPERSEDED_TEXTS
    trailer: str = InfrastructureGhConfig.DEFAULT_TRAILER
    sources: tuple[str, ...] = InfrastructureGhConfig.DEFAULT_SOURCES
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
    # Where `vibey-gh` appends its measurements (8.g), repository-relative: the
    # `.vibey-gh.toml [measure] log` key, not vibey's own `vibey.toml [measure]` table.
    measurement_log: str = ".vibey/measurements.jsonl"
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
    union_merge_paths: tuple[str, ...] = InfrastructureGhConfig.DEFAULT_UNION_MERGE_PATHS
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
        if not self.measurement_log.strip():
            raise ValueError("measure.log must be a non-empty path")
        InfrastructureGhConfig._unique_nonempty("install.union_merge_paths", self.union_merge_paths)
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
        InfrastructureGhConfig._unique_nonempty("merge_train.protected_paths", patterns)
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
        return self.trailer.split(":", 1)[0].strip() or InfrastructureGhConfig.DEFAULT_TRAILER_KEY
