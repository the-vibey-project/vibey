# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from vibey.infrastructure.gh.services.interfaces.repository_profile_config_interface import (
    RepositoryProfileConfigInterface,
)


@dataclass(frozen=True)
class RepositoryProfileConfig(RepositoryProfileConfigInterface):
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
        from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

        if self.squash_merge_commit_title not in ("", *InfrastructureGhConfig.SQUASH_TITLE_SOURCES):
            raise ValueError(
                "repository_profile.squash_merge_commit_title must be one of "
                f"{', '.join(InfrastructureGhConfig.SQUASH_TITLE_SOURCES)}"
            )
        if self.squash_merge_commit_message not in (
            "",
            *InfrastructureGhConfig.SQUASH_MESSAGE_SOURCES,
        ):
            raise ValueError(
                "repository_profile.squash_merge_commit_message must be one of "
                f"{', '.join(InfrastructureGhConfig.SQUASH_MESSAGE_SOURCES)}"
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
        InfrastructureGhConfig._unique_nonempty("repository_profile.topics", self.topics)
        if len(self.topics) > 20:
            raise ValueError("repository_profile.topics must contain at most 20 entries")
        if any(topic != topic.lower() or " " in topic for topic in self.topics):
            raise ValueError("repository_profile.topics must be lowercase and contain no spaces")
