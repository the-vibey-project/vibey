# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING

from vibey.cli.engine.models.family_view import FamilyView
from vibey.cli.engine.services.interfaces.models_interface import ModelsInterface

if TYPE_CHECKING:
    from vibey.cli.engine.services.models_command import ModelsCommand


class Models(ModelsInterface):
    """`vibey models`: the local model families, and what the Ollama on this machine says about them.

    Two halves. The families are data vibey holds (ADR-0093): each with the Ollama tag to start
    from and the command that fetches it, so they need no network. The installed models come
    from the Ollama at `VIBEY_OLLAMA_URL`, with the capabilities that Ollama itself reports for
    each, because tool-calling cannot be read off a model's name or template. No Ollama is
    reported, not fatal: the families still print. The human reading comes first; `--json` is
    the same facts for a program.
    """

    @staticmethod
    def vars_of(family: FamilyView) -> dict[str, str]:
        return {
            "key": family.key,
            "label": family.label,
            "suggested_tag": family.suggested_tag,
            "pull": family.pull,
        }

    @classmethod
    @functools.cache
    def models(cls) -> ModelsCommand:
        from vibey.cli.engine.services.models_command import ModelsCommand

        return ModelsCommand()

    """The command `vibey models` runs, annotated with the interface so `mypy --strict` checks the
class against its declared seam."""
