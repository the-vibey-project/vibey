# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.sovereign_chat_port_interface import (
    SovereignChatPortInterface,
)


@runtime_checkable
class RecordingSovereignChatInterface(SovereignChatPortInterface, Protocol):
    """A sovereign chat port that records each answer before handing it on."""
