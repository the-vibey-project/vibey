# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class InstructionText:
    """Declared by `interfaces/instruction_file_reader_interface.py::InstructionTextInterface`."""

    text: str
    inlined: tuple[str, ...]
    named: tuple[str, ...]
