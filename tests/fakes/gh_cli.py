# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A stand-in for one of the vibey-gh service classes the command line dispatches to."""

from __future__ import annotations

from typing import Any


class StandIn:
    """`over(Verdict, judge=...)` is a subclass whose named methods answer as given; every
    other method is the real one. It is handed to `Cli.main` in `CliServices`."""

    @staticmethod
    def over(real: type, **methods: Any) -> Any:
        unknown = [name for name in methods if not hasattr(real, name)]
        if unknown:
            raise AttributeError(f"{real.__name__} has no {unknown}")
        replaced = {name: staticmethod(method) for name, method in methods.items()}
        return type(f"StandIn{real.__name__}", (real,), replaced)
