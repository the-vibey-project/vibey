# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ImpactConfig:
    """The declared selection policy (`.github/test-impact.toml`).

    Every value is a key, so an adopter with another layout changes a file, not the code.
    Globs follow `ci-areas`: `*` is anything but `/`, `**` crosses `/`, anchored to the path.
    """

    map_path: str = ".vibey/test-impact.json"
    source_roots: tuple[str, ...] = ("src",)
    test_paths: tuple[str, ...] = ("tests/**",)
    test_file_globs: tuple[str, ...] = ("test_*.py", "*_test.py")
    full_paths: tuple[str, ...] = (
        "**/conftest.py",
        "**/pyproject.toml",
        "uv.lock",
        ".coveragerc",
        ".pre-commit-config.yaml",
        ".github/**",
    )
    always_paths: tuple[str, ...] = ()
    inert_paths: tuple[str, ...] = ("docs/**", "**/*.md", "changelog.d/**")
    default_base: str = "origin/develop"
    new_source_is_full: bool = False
    run_args: tuple[str, ...] = ("-p", "no:cacheprovider")
