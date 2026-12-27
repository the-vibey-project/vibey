# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""ETERNITY at the command line, read from `./vibey.toml` (#1178)."""

from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from pathlib import Path

from vibey.cli.engine.services.interfaces.eternity_command_interface import (
    EternityCommandInterface,
)
from vibey.infrastructure.engine.services.host_eternity_gate import HostEternityGate
from vibey.infrastructure.engine.services.interfaces.host_eternity_gate_interface import (
    HostEternityGateInterface,
)


class EternityCommand(EternityCommandInterface):
    def __init__(
        self,
        *,
        root: Path | None = None,
        environ: Mapping[str, str] | None = None,
        home: Path | None = None,
    ) -> None:
        self._root = root
        self._environ = environ
        self._home = home

    def gate(self, *, force: bool = False) -> HostEternityGateInterface | None:
        root = Path.cwd() if self._root is None else self._root
        return HostEternityGate.from_toml(
            root / "vibey.toml",
            home=Path.home() if self._home is None else self._home,
            environ=os.environ if self._environ is None else self._environ,
            force=force,
        )

    def status(self) -> list[str]:
        gate = self.gate()
        if gate is None:
            return [
                "off: set [eternity] enabled = true in vibey.toml, VIBEY_ETERNITY=1, "
                "or run `vibey worker --eternity`"
            ]
        return gate.describe()

    def doctor_section(self) -> Callable[[], tuple[list[str], bool]] | None:
        """`vibey doctor`'s lines, or None while ETERNITY is off; a bad table is a FAIL."""
        try:
            gate = self.gate()
        except ValueError as exc:
            failed = [f"eternity  FAIL: {exc}"]
            return lambda: (failed, False)
        if gate is None:
            return None
        return lambda: ([f"eternity  {line}" for line in gate.describe()], True)
