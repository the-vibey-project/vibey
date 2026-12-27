# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Test doubles for the forge adapters, shared by every forge test module.

Each stands in at a seam the production code declares (an adapter's `transport` field), so
no test patches an import to use one (sub-doctrine 9.b). Import with
`from forge_doubles import RecordingForge, RoutedTransport`: pytest puts `test/` on `sys.path`.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any


class RoutedTransport:
    """A forge transport that answers by route and records every request it is sent.

    A route is the API path for a GET and `"<path> <METHOD>"` for anything else, so a
    branch deletion is routed as `"repos/o/r/branches/x DELETE"`. Every request's `args`
    tuple is appended to `calls`, in order. A request with no route answers
    `([], "no route for <route>")`, so a test cannot pass by reaching a call it never named.
    """

    executable = "http (routed)"

    def __init__(self, routes: Mapping[str, tuple[Any, str]] | None = None) -> None:
        self.routes = dict(routes or {})
        self.calls: list[tuple[str, ...]] = []

    def survey(
        self,
        args: Sequence[str],
        *,
        cwd: Any = None,
        stdin: str | None = None,
    ) -> tuple[Any, str]:
        del cwd, stdin
        self.calls.append(tuple(args))
        path = args[0] if args else ""
        method = args[1].upper() if len(args) > 1 else "GET"
        route = path if method == "GET" else f"{path} {method}"
        return self.routes.get(route, ([], f"no route for {route}"))


class RecordingForge:
    """A forge adapter double for the modules that call the adapter.

    Scripted per verb by keyword, as `RecordingForge(change_request_facts=(facts, ""))`. A
    scripted verb returns its answer, or calls it with the verb's arguments when the answer
    is callable. `repository_name()` answers `("o/r", "")` unless scripted, and
    `for_repository(name)` records the call and returns this same double. `calls` lists every
    call as `(verb, *args, *sorted(kwargs.items()))`. An unscripted verb raises
    `AttributeError`, so a test cannot pass by calling a verb it never named.
    """

    def __init__(self, **answers: Any) -> None:
        self.answers: dict[str, Any] = {"repository_name": ("o/r", ""), **answers}
        self.calls: list[tuple[Any, ...]] = []

    def for_repository(self, repository: str) -> RecordingForge:
        self.calls.append(("for_repository", repository))
        return self

    def __getattr__(self, verb: str) -> Any:
        answers = self.__dict__.get("answers", {})
        if verb not in answers:
            raise AttributeError(f"RecordingForge was not scripted to answer {verb}")
        answer = answers[verb]

        def call(*args: Any, **kwargs: Any) -> Any:
            self.calls.append((verb, *args, *sorted(kwargs.items())))
            return answer(*args, **kwargs) if callable(answer) else answer

        return call
