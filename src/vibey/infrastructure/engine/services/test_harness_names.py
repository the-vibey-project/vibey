# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.infrastructure.engine.services.interfaces.test_harness_names_interface import (
    TestHarnessNamesInterface,
)


class TestHarnessNames(TestHarnessNamesInterface):
    """The bus objects of one machine's test queue, so each machine's runs execute where its
    worktrees are (ADR-0045 section 12)."""

    __test__ = False

    def __init__(self, *, prefix: str, instance: str) -> None:
        self._prefix = prefix
        self._instance = instance

    def exchange(self) -> str:
        return f"{self._prefix}.tests"

    def request_queue(self) -> str:
        return f"{self._prefix}.tests.{self._instance}"

    def routing_key(self) -> str:
        return self._instance

    def dead_exchange(self) -> str:
        return f"{self._prefix}.tests.dlx"

    def dead_queue(self) -> str:
        return f"{self._prefix}.tests.{self._instance}.dead"
