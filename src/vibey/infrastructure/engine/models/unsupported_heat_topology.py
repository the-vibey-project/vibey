# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.infrastructure.engine.models.heat import Heat


class UnsupportedHeatTopology(ValueError):
    def __init__(self, reason: str) -> None:
        super().__init__(f"{reason}: {Heat._SUPPORTED_NOTE}")
