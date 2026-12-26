# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An endpoint connector that answers from a script (#798)."""

from collections.abc import Mapping, Sequence


class ScriptedEndpointConnector:
    """Implements `EndpointConnectorInterface`, recording every `(endpoint, timeout_s)`.

    Each endpoint's answers are handed out in order and the last one repeats; an endpoint
    with no script is lost, as an unreachable one would be.
    """

    def __init__(self, answers: Mapping[str, Sequence[float | None]] | None = None) -> None:
        self.answers = {endpoint: list(script) for endpoint, script in (answers or {}).items()}
        self.calls: list[tuple[str, float]] = []

    def attempt(self, endpoint: str, *, timeout_s: float) -> float | None:
        self.calls.append((endpoint, timeout_s))
        script = self.answers.get(endpoint)
        if not script:
            return None
        return script.pop(0) if len(script) > 1 else script[0]
