# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The pytest11 entry point of the harness route (issue #460).

pytest loads this before coverage starts and in every project where vibey is installed, so it
imports only pytest at the top: the route itself is imported when a run asks for it."""

from typing import Any, ClassVar

import pytest

from vibey.cli.engine.services.interfaces.pytest_harness_route_plugin_interface import (
    PytestHarnessRoutePluginInterface,
)


class PytestHarnessRoutePlugin(PytestHarnessRoutePluginInterface):
    """The object pluggy registers: its class methods are the hooks, so no module-level
    instance is needed. Inert unless the ini or `VIBEY_HARNESS_ROUTE` switches routing on."""

    _route: ClassVar[Any] = None

    @classmethod
    def pytest_addoption(cls, parser: pytest.Parser) -> None:
        parser.addini(
            "vibey_harness_route",
            "how pytest runs reach vibey's test harness: off, locked or queue (ADR-0045)",
            default="off",
        )

    @classmethod
    @pytest.hookimpl(tryfirst=True)
    def pytest_cmdline_main(cls, config: pytest.Config) -> int | None:
        from vibey.cli.engine.services.pytest_harness_route import PytestHarnessRoute

        if cls._route is None:
            cls._route = PytestHarnessRoute()
        answer: int | None = cls._route.pytest_cmdline_main(config)
        return answer
