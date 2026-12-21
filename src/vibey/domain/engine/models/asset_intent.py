# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.asset_decision import AssetDecision


@dataclass(frozen=True, slots=True)
class AssetIntent:
    """What the answer asked for one asset, before the bounds are applied."""

    decision: AssetDecision
    feedback: str = ""
