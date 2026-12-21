# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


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
