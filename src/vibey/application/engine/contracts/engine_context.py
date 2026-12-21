# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.services.engine_descriptor import EngineDescriptor


@dataclass(frozen=True, slots=True)
class EngineContext:
    """One engine as vibey's own resolvers see it right now: its descriptor, whether it
    would run, the variable that switches it (a local engine has one), the model it runs
    when vibey chooses that model itself (gptossloop's `VIBEY_OLLAMA_MODEL`), and the argv
    template its `run` is built from (infrastructure/engines/argv.py)."""

    descriptor: EngineDescriptor
    enabled: bool
    run: tuple[str, ...]
    switch: str | None = None
    model: str | None = None
    # Whether the switch is on when nothing sets it: gptossloop's is (ADR-0064).
    on_by_default: bool = False
