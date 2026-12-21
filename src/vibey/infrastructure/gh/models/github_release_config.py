# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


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
