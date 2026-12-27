# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

type TomlTable = dict[str, Any]  # Any: what tomllib.loads returns; each reader checks its values


@dataclass(frozen=True)
class BranchHealthConfig:
    """`[branch_health]`: a red permanent branch is announced, once, in one issue.

    develop was red for a day and four pull requests merged over a failing `gates` with
    nothing saying so. The watched checks default to the branch's own required checks
    (`[rulesets.*] required_checks`), which is the definition of "this branch is green"
    the repository already declares; `checks` overrides that list for both branches.
    `labels` must already exist on the forge; none are applied by default.
    """

    enabled: bool = True
    checks: tuple[str, ...] = ()
    labels: tuple[str, ...] = ()
    # `"<check>"` or `"<check> :: <step>"` -> the command that reproduces that failure
    # locally; `{test}` is replaced by the first failing test id the job log names. The
    # most specific key wins, and a check with no entry is reported as unmapped.
    reproduce: tuple[tuple[str, str], ...] = ()
    test_id_pattern: str = r"^FAILED (\S+)"
    # The most of a failed job's log that is read; past it the tail is kept and said so.
    log_bytes: int = 4 * 1024 * 1024

    def __post_init__(self) -> None:
        from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

        InfrastructureGhConfig._unique_nonempty("branch_health.checks", self.checks)
        InfrastructureGhConfig._unique_nonempty("branch_health.labels", self.labels)
        InfrastructureGhConfig._unique_nonempty(
            "branch_health.reproduce", tuple(key for key, _ in self.reproduce)
        )
        if not all(command.strip() for _, command in self.reproduce):
            raise ValueError("branch_health.reproduce commands must be non-empty")
        try:
            re.compile(self.test_id_pattern)
        except re.error as exc:
            raise ValueError(f"branch_health.test_id_pattern is not a regex: {exc}") from exc
        if self.log_bytes < 1:
            raise ValueError("branch_health.log_bytes must be at least 1")

    @classmethod
    def from_table(cls, section: TomlTable) -> BranchHealthConfig:
        """`[branch_health]` as TOML hands it over, with `reproduce` frozen in order."""
        reproduce = section.get("reproduce", {})
        if not isinstance(reproduce, dict) or not all(
            isinstance(command, str) for command in reproduce.values()
        ):
            raise ValueError('branch_health.reproduce must be a table of "check" = "command"')
        scalars = {
            name: section[name]
            for name in ("enabled", "test_id_pattern", "log_bytes")
            if name in section
        }
        return cls(
            **scalars,
            checks=tuple(section.get("checks", ())),
            labels=tuple(section.get("labels", ())),
            reproduce=tuple((str(key), command) for key, command in reproduce.items()),
        )
