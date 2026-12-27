# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.vibey_error import VibeyError


class UnknownEventKind(VibeyError):
    def __init__(self, kind: str) -> None:
        self.kind = kind
        super().__init__(f"engine emitted an event kind vibey does not recognize: {kind!r}")
