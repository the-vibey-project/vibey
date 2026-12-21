# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.skills_context_compiler_interface import (
    SkillsContextCompilerInterface,
)


@runtime_checkable
class VibeySkillsContextCompilerInterface(SkillsContextCompilerInterface, Protocol):
    """Compiles repository skills into an application context packet."""
