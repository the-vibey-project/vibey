# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MediaCandidate:
    provider_id: str
    base_weight: int
    current: int
    order: int

    @property
    def effective_weight(self) -> int:
        return max(0, self.base_weight)
