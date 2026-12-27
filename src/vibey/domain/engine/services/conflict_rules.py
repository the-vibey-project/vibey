# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Sequence

from vibey.domain.engine.models.conflict_rule import ConflictRule
from vibey.domain.engine.services.interfaces.conflict_rules_interface import ConflictRulesInterface
from vibey.domain.engine.services.state_sync_support import StateSyncSupport
from vibey.domain.engine.services.table_spec import TableSpec


class ConflictRules(ConflictRulesInterface):
    """Reads a table-to-rule override list, `table=rule,table=rule`, onto the tables."""

    def apply(
        self, text: str, specs: Sequence[TableSpec] = StateSyncSupport.TABLES
    ) -> tuple[TableSpec, ...]:
        rules: dict[str, ConflictRule] = {}
        names = {spec.name for spec in specs}
        for item in (part.strip() for part in text.split(",")):
            if not item:
                continue
            table, equals, rule = (piece.strip() for piece in item.partition("="))
            if not equals or table not in names:
                raise ValueError(f"{item!r} is not table=rule for a synced table")
            try:
                rules[table] = ConflictRule(rule)
            except ValueError:
                raise ValueError(
                    f"{rule!r} is not a rule: one of {', '.join(r.value for r in ConflictRule)}"
                ) from None
        return tuple(
            spec.with_rule(rules[spec.name]) if spec.name in rules else spec for spec in specs
        )
