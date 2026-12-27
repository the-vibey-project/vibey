# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.run_inputs_settings import RunInputsSettings


@dataclass(frozen=True, slots=True)
class TrustedRunInputsSettings:
    """The `[inputs]` limits as the person sets them, and what a project tried to say.

    ``settings`` comes from the person's own `vibey.toml` only. ``notices`` holds one line when
    a project's file carried an `[inputs]` table: it was ignored, never applied, and the person
    is told so (ADR-0101; SP-LOOPS Phase 3)."""

    settings: RunInputsSettings
    notices: tuple[str, ...] = ()
