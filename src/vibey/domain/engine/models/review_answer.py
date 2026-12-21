# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass

from vibey.domain.engine.models.asset_intent import AssetIntent


@dataclass(frozen=True, slots=True)
class ReviewAnswer:
    intents: Mapping[str, AssetIntent]
    reject_direction: bool = False
    direction_feedback: str = ""
