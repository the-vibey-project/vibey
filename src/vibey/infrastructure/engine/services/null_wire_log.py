# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping

from vibey.infrastructure.engine.services.interfaces.null_wire_log_interface import (
    NullWireLogInterface,
)


class NullWireLog(NullWireLogInterface):
    """The wire log when nobody asked for one."""

    def request(self, call: str, attempt: int, url: str, payload: Mapping[str, object]) -> None:
        return None

    def chunk(self, call: str, attempt: int, *, content: str, thinking: str) -> None:
        return None

    def response(
        self, call: str, attempt: int, body: Mapping[str, object], elapsed_seconds: float
    ) -> None:
        return None

    def error(self, call: str, attempt: int, error: BaseException, elapsed_seconds: float) -> None:
        return None
