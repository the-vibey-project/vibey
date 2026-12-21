# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class QueueAttachment:
    """What the broker reports a queue carries: its type, the policy applied to it, and
    the effective definition -- the policy in force, not the one written."""

    queue: str
    kind: str
    policy: str | None
    effective: dict[str, object] = field(default_factory=dict)
