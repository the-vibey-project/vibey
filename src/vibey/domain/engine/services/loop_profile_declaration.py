# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping

from vibey.domain.engine.services.interfaces.loop_profile_declaration_interface import (
    LoopProfileDeclarationInterface,
)


class LoopProfileDeclaration(LoopProfileDeclarationInterface):
    """Reads `[loop_profile] name = "..."` off a project's config record (ADR-0139)."""

    KEY = "loop_profile"

    def name_from(self, config: Mapping[str, object]) -> str | None:
        raw = config.get(self.KEY)
        if raw is None:
            return None
        if not isinstance(raw, Mapping) or set(raw) != {"name"}:
            raise ValueError(f"[{self.KEY}] must hold `name` and nothing else")
        name = raw["name"]
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"{self.KEY}.name must name a [loop_services.profiles.<name>] table")
        return name
