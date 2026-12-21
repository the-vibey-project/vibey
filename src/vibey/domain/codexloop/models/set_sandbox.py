# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.codexloop.models.sandbox_mode import SandboxMode


@dataclass(frozen=True, slots=True)
class SetSandbox:
    sandbox: SandboxMode

    def to_dict(self) -> dict[str, object]:
        return {"kind": "set_sandbox", "sandbox": self.sandbox.value}
