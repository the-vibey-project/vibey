# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The drift half of `vibey-gh check --ci`, as a declared seam (#801)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from vibey.infrastructure.gh.services.action import Action
from vibey.infrastructure.gh.services.fallback_pin_resolver import FallbackPinResolver
from vibey.infrastructure.gh.services.interfaces.managed_automation_drift_interface import (
    ManagedAutomationDriftInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.gh_config import GhConfig
    from vibey.infrastructure.gh.services.interfaces.fallback_pin_resolver_interface import (
        FallbackPinResolverInterface,
    )


class ManagedAutomationDrift(ManagedAutomationDriftInterface):
    """Compares the committed automation with what `cfg` renders. Per-clone git config is not
    read (`local=False`), so no subprocess runs and nothing leaves the machine."""

    def __init__(self, resolver: FallbackPinResolverInterface | None = None) -> None:
        self._resolver = resolver

    def problems(self, cfg: GhConfig) -> tuple[str, ...]:
        pin = (self._resolver or FallbackPinResolver()).resolve(cfg)
        _, problems = Action.installed(cfg, local=False, fallback_pin=pin)
        return tuple(problems)
