# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import PurePosixPath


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
        from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

        InfrastructureGhConfig._unique_nonempty("marketplace.members", self.members)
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
