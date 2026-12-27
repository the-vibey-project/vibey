# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
import re
from typing import TYPE_CHECKING, Final

from vibey.infrastructure.gh.services.interfaces.channels_interface import ChannelsInterface

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.channel_registry_loader import ChannelRegistryLoader
    from vibey.infrastructure.gh.services.channel_renderer import ChannelRenderer


class Channels(ChannelsInterface):
    """A declared release-channel registry and the renderer for each channel's templates.

    Sub-doctrine 2.b: every packaging definition lives in the repository as code, and every
    channel is a support surface published by the same automation as everything else. This is
    the conductor's data layer (ADR-0019): one generic registry format and one renderer. Nothing
    here names a project, AUR or Homebrew (12.c). Stdlib only; `tomllib` is stdlib.
    """

    SCHEMA: Final = 1

    PUBLISHERS: Final = (
        "workflow",
        "in-tree",
        "release-asset",
        "git-push",
        "pull-request",
        "command",
    )

    _NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")

    _CREDENTIAL = re.compile(r"^[A-Z][A-Z0-9_]{0,63}$")

    _REPOSITORY = re.compile(r"^[\w.-]+/[\w.-]+$")

    _TOKEN = re.compile(r"@([A-Z][A-Z0-9_]*)(?::([^@\s]+))?@")

    _TOP_LEVEL_KEYS: Final = frozenset(
        {
            "schema",
            "repository",
            "governance_url",
            "governance_path",
            "release_tag",
            "release_url",
            "committer_name",
            "committer_email",
            "channel",
        }
    )

    _PROBE_KEYS: Final = frozenset({"url", "json", "pattern", "accept"})

    _TEXT_KEYS: Final = (
        "workflow",
        "job",
        "remote",
        "push_branch",
        "commit_message",
        "upstream",
        "base",
        "branch_name",
        "pr_title",
        "pr_body",
    )

    _REQUIRED_BY_PUBLISHER: Final = {
        "workflow": ("workflow", "job"),
        "git-push": ("remote", "files"),
        "pull-request": ("upstream", "base", "pr_title", "pr_body", "files"),
        "release-asset": ("assets",),
        "command": ("commands",),
    }

    @classmethod
    @functools.cache
    def channel_registry_loader(cls) -> ChannelRegistryLoader:
        from vibey.infrastructure.gh.services.channel_registry_loader import ChannelRegistryLoader

        return ChannelRegistryLoader()

    @classmethod
    @functools.cache
    def channel_renderer(cls) -> ChannelRenderer:
        from vibey.infrastructure.gh.services.channel_renderer import ChannelRenderer

        return ChannelRenderer()
