# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `MarketplaceSource` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.marketplace_source_rule_interface import (
        MarketplaceSourceRuleInterface,
    )


@runtime_checkable
class MarketplaceSourceInterface(Protocol):
    @classmethod
    def marketplace_source_rule(cls) -> MarketplaceSourceRuleInterface: ...
