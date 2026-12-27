# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class AdvisoriesConfig:
    """`[advisories]`: the dependency-advisory gate, and where its declared exceptions live.

    `vibey-gh advisory-check` fails on every advisory `npm audit` reports at `audit_level` or
    worse, exactly as `npm audit --audit-level=<level>` does, unless `exceptions_file` holds
    an exception for it. An exception is a decision somebody reviewed, not a skip: it names
    the advisory, the package and the workspace, says why the vulnerable code is not
    reached, and expires -- at most `max_exception_days` after it was added -- so it is
    re-decided rather than forgotten. The check prints every exception it honours and fails
    on one that has expired, one that no longer matches anything, and one whose package now
    has a patched release. `warn_days` before expiry it says so out loud.

    `on_unavailable` decides the one case the gate cannot decide: the advisory service
    itself is unreachable (a network timeout or a 5xx), so no audit happened. The default
    `fail` keeps the gate closed. `warn` prints `::warning::` naming the workspace and the
    reason, and does not block; it is opt-in, recorded here, and never applies to an audit
    npm did run -- a malformed report, a missing lockfile or a real advisory still fails.
    """

    audit_level: str = "high"
    exceptions_file: str = ".github/advisory-exceptions.toml"
    max_exception_days: int = 30
    warn_days: int = 7
    on_unavailable: str = "fail"

    def __post_init__(self) -> None:
        from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

        if self.audit_level not in InfrastructureGhConfig.AUDIT_LEVELS:
            raise ValueError(
                f"advisories.audit_level must be one of {', '.join(InfrastructureGhConfig.AUDIT_LEVELS)}:"
                f" {self.audit_level!r}"
            )
        if self.on_unavailable not in InfrastructureGhConfig.UNAVAILABLE_POLICIES:
            raise ValueError(
                f"advisories.on_unavailable must be one of"
                f" {', '.join(InfrastructureGhConfig.UNAVAILABLE_POLICIES)}: {self.on_unavailable!r}"
            )
        object.__setattr__(
            self,
            "exceptions_file",
            InfrastructureGhConfig._repository_relative(
                "advisories.exceptions_file", self.exceptions_file
            ),
        )
        for key, value, floor in (
            ("max_exception_days", self.max_exception_days, 1),
            ("warn_days", self.warn_days, 0),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or value < floor:
                raise ValueError(f"advisories.{key} must be an integer of at least {floor}")
        if self.warn_days > self.max_exception_days:
            raise ValueError("advisories.warn_days must not exceed max_exception_days")

    @classmethod
    def from_table(cls, table: Mapping[str, object]) -> AdvisoriesConfig:
        """`[advisories]` as written, every absent key falling back to the default."""
        known = {f.name for f in dataclasses.fields(cls)}
        unknown = sorted(set(table) - known)
        if unknown:
            raise ValueError(f"advisories: unknown key(s) {', '.join(unknown)}")
        return cls(**dict(table))  # type: ignore[arg-type]
