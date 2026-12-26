# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, ClassVar

from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig


@dataclass(frozen=True)
class ForgejoRulesProfile:
    """What a repository declares for the ruleset rules Forgejo cannot express (ADR-0096).

    `map` names rules to translate to the nearest Forgejo setting; `waive` pairs a rule with
    the written reason for going without it. A rule named in neither stays refused.
    """

    REFUSED_RULES: ClassVar[tuple[str, ...]] = (
        "required_linear_history",
        "merge_queue",
        "required_review_thread_resolution",
        "require_code_owner_review",
        "require_last_push_approval",
        "bypass_actors",
    )
    MAPPABLE_RULES: ClassVar[tuple[str, ...]] = (
        "require_last_push_approval",
        "require_code_owner_review",
    )
    MIN_REASON: ClassVar[int] = 10

    map: tuple[str, ...] = ()
    waive: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        InfrastructureGhConfig._unique_nonempty("rulesets.forgejo.map", self.map)
        for name in self.map:
            if name not in self.MAPPABLE_RULES:
                raise ValueError(
                    f"rulesets.forgejo.map: {name} has no Forgejo equivalent;"
                    " waive it with a reason or leave it refused"
                )
        for name, reason in self.waive:
            if name not in self.REFUSED_RULES:
                raise ValueError(
                    f"rulesets.forgejo.waive.{name}: not one of the rules Forgejo refuses"
                    f" ({', '.join(self.REFUSED_RULES)})"
                )
            if not isinstance(reason, str) or len(reason.strip()) < self.MIN_REASON:
                raise ValueError(
                    f"rulesets.forgejo.waive.{name}: a reason of at least"
                    f" {self.MIN_REASON} characters is required"
                )
            if name in self.map:
                raise ValueError(f"rulesets.forgejo: {name} is both mapped and waived; choose one")

    @classmethod
    def from_table(cls, section: Any) -> ForgejoRulesProfile:
        """`[rulesets.forgejo]` as TOML hands it over."""
        if not isinstance(section, dict):
            raise ValueError("rulesets.forgejo must be a table")
        unknown = sorted(set(section) - {"map", "waive"})
        if unknown:
            raise ValueError(f"rulesets.forgejo has unknown keys: {', '.join(unknown)}")
        mapped = section.get("map", [])
        if not isinstance(mapped, list) or not all(isinstance(name, str) for name in mapped):
            raise ValueError("rulesets.forgejo.map must be a list of rule names")
        waived = section.get("waive", {})
        if not isinstance(waived, dict):
            raise ValueError("rulesets.forgejo.waive must be a table of rule = reason")
        return cls(map=tuple(mapped), waive=tuple(waived.items()))
