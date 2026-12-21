# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.publish_kind import PublishKind


@dataclass(frozen=True, slots=True)
class PublishResult:
    """Where the work now is. `already_there` is true when a retry found it published."""

    url: str
    kind: "PublishKind"
    already_there: bool = False
