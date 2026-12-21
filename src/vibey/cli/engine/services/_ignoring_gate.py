# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.cli.engine.services.interfaces.ignoring_gate_interface import IgnoringGateInterface
from vibey.infrastructure.engine.services.interfaces.host_sabbath_gate_interface import (
    HostSabbathGateInterface,
)


class _IgnoringGate(IgnoringGateInterface, HostSabbathGateInterface):
    """A host gate that never holds: what `--ignore-sabbath` swaps in for one command.
    Everything but `hold` is the host's own answer."""

    def __init__(self, inner: HostSabbathGateInterface) -> None:
        self._inner = inner

    def hold(self) -> None:
        return None

    def describe(self) -> list[str]:
        return [*self._inner.describe(), "ignored: --ignore-sabbath was given for this command"]

    def location_resolved(self) -> bool:
        return self._inner.location_resolved()
