# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey-gh doctor`: will this repository's automation actually work?

`check` answers "is the provenance intact?". Nothing answered the question every adoption
failure this family suffered was an instance of — "will the machinery function?" — and
each of the checks below encodes one failure that cost real debugging time on a live
repository before it was understood:

- a configuration key in the wrong section is silently ignored, so the feature it
  configures silently stays at defaults while every render looks green;
- `pr_automation.enabled` defaults true, so a repository without pr-evaluate.yml and
  pr-review.yml has a
  merge train that refuses every pull request with "gate has not passed" — green,
  mergeable, and stuck forever (an error only where the gates or the merge train is
  installed: a repository whose `[install] workflows` declines them both gets a note instead);
- ruff configured to select E cannot coexist with the 230-character provenance header,
  so CI fails on every stamped file;
- two workflows both deploying GitHub Pages silently contend for the same site;
- a header carrying a superseded fingerprint text sits invisible under the current one.

Everything here reads files already on disk. No network, no credentials, no execution.
"""

from __future__ import annotations

import dataclasses
import os
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar
from urllib.parse import urlsplit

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
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.models.github_release_config import GithubReleaseConfig
from vibey.infrastructure.gh.models.issue_automation_config import IssueAutomationConfig
from vibey.infrastructure.gh.models.local_models_config import LocalModelsConfig
from vibey.infrastructure.gh.models.marketplace_config import MarketplaceConfig
from vibey.infrastructure.gh.models.pin_actions_config import PinActionsConfig
from vibey.infrastructure.gh.models.pr_automation_config import PrAutomationConfig
from vibey.infrastructure.gh.models.pr_automation_fallback_config import PrAutomationFallbackConfig
from vibey.infrastructure.gh.models.pr_automation_observability_config import (
    PrAutomationObservabilityConfig,
)
from vibey.infrastructure.gh.models.realign_config import RealignConfig
from vibey.infrastructure.gh.models.sabbath_config import SabbathConfig
from vibey.infrastructure.gh.models.skip_markers_config import SkipMarkersConfig
from vibey.infrastructure.gh.models.tidy_config import TidyConfig
from vibey.infrastructure.gh.models.unattended_approval_config import UnattendedApprovalConfig
from vibey.infrastructure.gh.models.workflow_names_config import WorkflowNamesConfig
from vibey.infrastructure.gh.models.yank_config import YankConfig
from vibey.infrastructure.gh.services.gate_ladder_service import GateLadderService
from vibey.infrastructure.gh.services.git_origin_reader import GitOriginReader
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.finding_interface import FindingInterface
from vibey.infrastructure.gh.services.interfaces.git_origin_reader_interface import (
    GitOriginReaderInterface,
)
from vibey.infrastructure.gh.services.platform_config import PlatformConfig
from vibey.infrastructure.gh.services.report import Report
from vibey.infrastructure.gh.services.repository_profile_config import RepositoryProfileConfig
from vibey.infrastructure.gh.services.runners_config import RunnersConfig
from vibey.infrastructure.gh.services.social_signals_config import SocialSignalsConfig


@dataclass
class Finding(FindingInterface):
    # "error" breaks the automation and exits nonzero; "warning" is a real problem that
    # blocks nothing; "info" is a fact about a deliberate choice, printed and never counted.
    severity: str
    message: str

    @staticmethod
    def _fields(cls: type) -> set[str]:
        return {f.name for f in dataclasses.fields(cls)}

    _SECTION_KEYS: ClassVar[dict[str, set[str] | None]] = {
        "fingerprint": {"sources", "text", "superseded_texts", "trailer"},
        "version": {"files", "content_paths", "code_paths", "max_major", "regenerate"},
        "branches": {"integration", "release"},
        "merge_train": {"owner", "trusted_authors", "restack_conflicts", "protected_paths"},
        "promotion": {"schedules"},
        "install": {
            "workflows",
            "pin_version",
            "pin",
            "union_merge_paths",
            "self_source",
            "fallback_package",
        },
        # `pr_af` is retired: a leftover disabled table is harmless, and an enabled one is
        # refused by the loader.
        "pr_automation": _fields(PrAutomationConfig) | {"observability", "fallback", "pr_af"},
        "unattended_approval": _fields(UnattendedApprovalConfig),
        "issue_automation": _fields(IssueAutomationConfig),
        # The loader still reads the former names of the two automation-doc keys, so an
        # adopter's config that predates the rename keeps working.
        "documentation": _fields(DocumentationConfig)
        | {"github_readme_sections", "github_readme_min_words"},
        "marketplace": _fields(MarketplaceConfig),
        "yank": _fields(YankConfig),
        "ai": _fields(AiConfig),
        "conversation": _fields(ConversationConfig),
        "branch_sync": _fields(BranchSyncConfig),
        "sabbath": _fields(SabbathConfig),
        "autonomy": _fields(AutonomyConfig),
        "realign": _fields(RealignConfig),
        "github_release": _fields(GithubReleaseConfig),
        # `groups` and `type_words` are sub-tables, and fields of the dataclass.
        "announce": _fields(AnnounceConfig),
        "repository_profile": _fields(RepositoryProfileConfig),
        "skip_markers": _fields(SkipMarkersConfig),
        "changelog": _fields(ChangelogConfig),
        "advisories": _fields(AdvisoriesConfig),
        "forge_retry": _fields(ForgeRetryConfig),
        "branch_health": _fields(BranchHealthConfig),
        "pin_actions": _fields(PinActionsConfig),
        "social_signals": _fields(SocialSignalsConfig) | {"entries"},
        "tidy": _fields(TidyConfig),
        "platform": _fields(PlatformConfig),
        "runners": _fields(RunnersConfig),
        "workflow_names": _fields(WorkflowNamesConfig),
        # `requirements` is one table per stage, and stage names are adopter-defined; the
        # loader and `vibey.infrastructure.gh.feasibility` validate what is inside it, loudly.
        "estimate": _fields(EstimateConfig),
        "local_models": _fields(LocalModelsConfig),
        # Its one key loads onto `GhConfig.measurement_log`.
        "measure": {"log"},
        "gates": set(GateLadderService.KEYS),
        # free-form: per-branch tables validated by their own machinery
        "rulesets": None,
    }

    _NESTED_KEYS: ClassVar[dict[str, set[str]]] = {
        "pr_automation.observability": _fields(PrAutomationObservabilityConfig),
        "pr_automation.fallback": _fields(PrAutomationFallbackConfig),
        # The forecast's own table, read by `EstimateConfig` under these names (its dataclass
        # fields carry a `forecast_` prefix, so `_fields(EstimateConfig)` cannot name them).
        "estimate.phi": {"min_graded_runs", "min_varied", "ridge"},
        "estimate.forecast": {
            "ledger",
            "report",
            "billing_ledger",
            "publish_billing",
            "predictions",
            "phi_floor",
            "phi_epsilon",
            "phi_exponent",
            "unknown_factor",
            "size_weights",
        },
    }

    @staticmethod
    def _check_unknown_keys(root: Path) -> list[Finding]:
        """A key in the wrong section is silently ignored — observed as a Google Analytics id
        that landed inside a comment-matched section and left GA_ID empty while every check
        stayed green. Naming the stray is the whole fix."""
        path = root / InfrastructureGhConfig.CONFIG_NAME
        if not path.is_file():
            return []
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        findings: list[Finding] = []
        for section, value in data.items():
            if section not in Finding._SECTION_KEYS:
                findings.append(
                    Finding(
                        "error", f"[{section}] is not a section vibey-gh reads; its keys do nothing"
                    )
                )
                continue
            allowed = Finding._SECTION_KEYS[section]
            if allowed is None or not isinstance(value, dict):
                continue
            for key, sub in value.items():
                dotted = f"{section}.{key}"
                if dotted in Finding._NESTED_KEYS:
                    for nested in sub:
                        if nested not in Finding._NESTED_KEYS[dotted]:
                            findings.append(
                                Finding(
                                    "error",
                                    f"[{dotted}] {nested} is not a key vibey-gh reads; it is silently ignored",
                                )
                            )
                    continue
                if key not in allowed:
                    findings.append(
                        Finding(
                            "error",
                            f"[{section}] {key} is not a key vibey-gh reads; it is silently ignored",
                        )
                    )
        return findings

    @staticmethod
    def _check_gate_installed(cfg: GhConfig) -> list[Finding]:
        """The stuck train, reported as an error only where a train can actually get stuck.

        Every adopter of the README's starter config (`[install] workflows =
        ["provenance.yml"]`) got this as an ERROR and a nonzero exit: `pr_automation.enabled`
        defaults true, and that repository deliberately took neither the gate nor the merge
        train, so nothing in it was broken. The failure is real exactly when the gate is
        managed but absent, or when the managed merge train will demand a gate that is not
        managed. A repository that declined both gets the fact as a note, because running
        `vibey-gh merge-train` by hand would still wait on a gate that never reports.
        """
        if not cfg.pr_automation.enabled:
            return []
        split = ("pr-evaluate.yml", "pr-review.yml")
        if all((cfg.root / ".github" / "workflows" / name).is_file() for name in split):
            return []
        # `managed_workflows` is `[install] workflows`; None (the key absent) means all of them.
        # Declining the gates AND the merge train is the note-worthy starter default; taking the
        # train but not the gates is the stuck train, an error.
        declined = cfg.managed_workflows is not None and not (
            (set(split) | {"merge-train.yml"}) & set(cfg.managed_workflows)
        )
        if declined:
            return [
                Finding(
                    "info",
                    "pr_automation.enabled is true (the default) but [install] workflows takes "
                    "neither pr-evaluate.yml/pr-review.yml nor merge-train.yml, so nothing here "
                    "runs the "
                    "gate. Harmless unless you run `vibey-gh merge-train` by hand — it would "
                    "wait on a gate that never reports. Set [pr_automation] enabled = false to "
                    "say so explicitly.",
                )
            ]
        return [
            Finding(
                "error",
                "pr_automation.enabled is true but neither .github/workflows/pr-evaluate.yml nor "
                ".github/workflows/pr-review.yml is installed — the merge train will refuse "
                "every pull request with 'PR automation gates have not passed'. Add "
                '"pr-evaluate.yml" and "pr-review.yml" to [install] workflows and run '
                "`vibey-gh install`, or set [pr_automation] enabled = false.",
            )
        ]

    @staticmethod
    def _check_ruff_e501(cfg: GhConfig) -> list[Finding]:
        """ruff selecting E cannot coexist with the exact 230-character header `check`
        enforces byte-for-byte: every stamped file fails E501. Observed as a red CI on every
        source file the moment a repository was stamped."""
        path = cfg.root / "pyproject.toml"
        if not path.is_file():
            return []
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        lint = (data.get("tool", {}).get("ruff", {}) or {}).get("lint", {}) or {}
        select = lint.get("select", [])
        ignore = set(lint.get("ignore", []))
        selects_e = any(entry in ("E", "E5", "E501") for entry in select)
        if not selects_e or "E501" in ignore or "E" in ignore:
            return []
        limit = (data.get("tool", {}).get("ruff", {}) or {}).get("line-length", 88)
        if len(cfg.header) <= int(limit):
            return []
        return [
            Finding(
                "error",
                f"ruff selects E with line-length {limit}, and the provenance header is "
                f'{len(cfg.header)} characters — every stamped file fails E501. Add "E501" to '
                "[tool.ruff.lint] ignore; the formatter still enforces width on code.",
            )
        ]

    @staticmethod
    def _check_pages_contention(cfg: GhConfig) -> list[Finding]:
        """Two workflows calling deploy-pages silently fight over one site; whichever runs
        last wins. Observed as a hand-authored docs.yml and release-surfaces.yml trading the
        front page."""
        workflows = cfg.root / ".github" / "workflows"
        if not workflows.is_dir():
            return []
        deployers = [
            p.name
            for p in sorted(workflows.glob("*.yml"))
            if "actions/deploy-pages" in p.read_text(encoding="utf-8")
        ]
        if len(deployers) <= 1:
            return []
        names = ", ".join(deployers)
        return [
            Finding(
                "error",
                f"{len(deployers)} workflows deploy GitHub Pages ({names}) — they contend for "
                "the same site and whichever runs last wins. Keep exactly one owner.",
            )
        ]

    @staticmethod
    def _check_superseded_headers(cfg: GhConfig) -> list[Finding]:
        stale = [
            p
            for p in Report.sources(cfg)
            if Report.superseded_headers(p.read_text(encoding="utf-8"), cfg) > 0
        ]
        if not stale:
            return []
        return [
            Finding(
                "warning",
                f"{len(stale)} file(s) carry a superseded fingerprint header — "
                "`vibey-gh check --apply` replaces them in place.",
            )
        ]

    @staticmethod
    def _check_actions_forge(cfg: GhConfig, env: Mapping[str, str]) -> list[Finding]:
        """A GitHub runner driving the undeclared Forgejo default talks to the wrong forge.

        Forgejo Actions sets `GITHUB_ACTIONS` too, so the server URL tells the two apart.
        A warning only: a GitHub mirror may relay a Forgejo source of truth on purpose (8.b).
        """
        server = urlsplit(env.get("GITHUB_SERVER_URL", "")).hostname
        on_github = env.get("GITHUB_ACTIONS") == "true" and server == "github.com"
        if not on_github or cfg.platform.kind != "forgejo":
            return []
        if cfg.platform.host:
            return [
                Finding(
                    "info",
                    f"[platform] forgejo at {cfg.platform.host} while GitHub Actions runs the "
                    "automation: a relay, by declaration",
                )
            ]
        return [
            Finding(
                "warning",
                "GitHub Actions is running this repository's automation, but [platform] kind is "
                "'forgejo' (the default when undeclared), so every command on the forge adapter "
                'talks to forgejo.local. Declare [platform] kind = "github" in .vibey-gh.toml; '
                "or, if GitHub relays a Forgejo source of truth on purpose, set [platform] host "
                "to that Forgejo host.",
            )
        ]

    @staticmethod
    def _check_platform_declared(cfg: GhConfig, origin: GitOriginReaderInterface) -> list[Finding]:
        """An adopter on a hosted forge who declares no `[platform]` is driven as Forgejo.

        Only a `kind` declares a forge. An unparsable config is `_check_unknown_keys`' to report.
        """
        from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

        path = cfg.root / InfrastructureGhConfig.CONFIG_NAME
        if path.is_file():
            try:
                data = tomllib.loads(path.read_text(encoding="utf-8"))
            except tomllib.TOMLDecodeError:
                return []
            if "kind" in data.get("platform", {}):
                return []
        if cfg.platform.kind != "forgejo":
            return []
        host = origin.host_of(origin.origin_url(cfg.root))
        if host not in cfg.platform.hosted_origin_hosts:
            return []
        return [
            Finding(
                "warning",
                f"origin is on {host}, a hosted forge, but .vibey-gh.toml declares no "
                "[platform]: vibey-gh will drive this repository as a self-hosted Forgejo (the "
                "sovereign default, 8.b). Declare the forge it lives on, e.g. [platform] "
                'kind = "github".',
            )
        ]

    @staticmethod
    def diagnose(
        cfg: GhConfig | None = None,
        root: Path | None = None,
        *,
        env: Mapping[str, str] | None = None,
        origin: GitOriginReaderInterface | None = None,
    ) -> list[Finding]:
        from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

        cfg = cfg or InfrastructureGhConfig.load_config(root)
        findings: list[Finding] = []
        findings += Finding._check_unknown_keys(cfg.root)
        note = PlatformConfig.declaration_note_for(cfg.root)
        if note:
            findings.append(Finding("info", note))
        findings += Finding._check_gate_installed(cfg)
        findings += Finding._check_ruff_e501(cfg)
        findings += Finding._check_pages_contention(cfg)
        findings += Finding._check_superseded_headers(cfg)
        findings += Finding._check_actions_forge(cfg, os.environ if env is None else env)
        findings += Finding._check_platform_declared(cfg, origin or GitOriginReader())
        return findings
