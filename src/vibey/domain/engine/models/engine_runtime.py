# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.services.circuit import Circuit
from vibey.domain.engine.services.engine_descriptor import EngineDescriptor


@dataclass(frozen=True, slots=True)
class EngineRuntime:
    engine_id: EngineId
    descriptor: EngineDescriptor
    circuit: Circuit
    installed: bool
    conformance_ok: bool
    auth_valid: bool
    auth_detail: str | None = None
