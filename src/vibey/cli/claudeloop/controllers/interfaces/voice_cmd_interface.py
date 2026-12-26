# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `VoiceCmd` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class VoiceCmdInterface(Protocol):
    @staticmethod
    def start() -> None:
        """Start voice input (not yet implemented)."""
        ...

    @staticmethod
    def stop() -> None:
        """Stop voice input (not yet implemented)."""
        ...

    @staticmethod
    def status() -> None:
        """Show voice subsystem status."""
        ...

    @staticmethod
    def speak(ctx: Any, text: str = ...) -> None:
        """Speak text using the system TTS (macOS say or espeak)."""
        ...
