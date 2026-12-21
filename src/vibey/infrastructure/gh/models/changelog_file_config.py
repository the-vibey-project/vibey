# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath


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
        from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

        changelog = InfrastructureGhConfig._repository_relative(
            "changelog.files.changelog", self.changelog
        )
        object.__setattr__(self, "changelog", changelog)
        default = str(PurePosixPath(changelog).parent / "changelog.d")
        fragments = InfrastructureGhConfig._repository_relative(
            "changelog.files.fragments", self.fragments or default
        )
        if fragments == ".":
            raise ValueError("changelog.files.fragments must name a directory, not the root")
        object.__setattr__(self, "fragments", fragments)
        if not isinstance(self.unreleased, str) or not self.unreleased.strip():
            raise ValueError("changelog.files.unreleased must be a non-empty heading")
        if "\n" in self.unreleased or "\r" in self.unreleased:
            raise ValueError("changelog.files.unreleased must be a single line")
        if not isinstance(self.versioned, bool):
            raise ValueError("changelog.files.versioned must be a boolean")  # noqa: TRY004
