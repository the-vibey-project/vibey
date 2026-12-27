# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import typer

from vibey.cli.claudeloop.controllers.interfaces.voice_cmd_interface import VoiceCmdInterface
from vibey.cli.claudeloop.services.claudeloop_composition import ClaudeloopComposition


class VoiceCmd(VoiceCmdInterface):
    """The module-level members that lived in `vibey.cli.claudeloop.controllers.voice_cmd`."""

    app = typer.Typer(help="Voice input/output (optional vibey[voice] extras)")

    @staticmethod
    def _voice_hint() -> None:
        typer.echo(
            "Voice features require optional dependencies. Install with:\n  pip install 'vibey[voice]'",
            err=True,
        )

    @staticmethod
    @app.command("start")
    def start() -> None:
        """Start voice input (not yet implemented)."""
        typer.echo(
            "Voice input is not wired yet. "
            "Install vibey[voice] for future support; use prompt/stop for now.",
            err=True,
        )
        VoiceCmd._voice_hint()
        raise typer.Exit(code=1)

    @staticmethod
    @app.command("stop")
    def stop() -> None:
        """Stop voice input (not yet implemented)."""
        typer.echo("Voice input is not active (stub).", err=True)
        raise typer.Exit(code=1)

    @staticmethod
    @app.command("status")
    def status() -> None:
        """Show voice subsystem status."""
        typer.echo("Voice subsystem: not running (stub)")

    @staticmethod
    def speak(
        ctx: typer.Context,
        text: str = typer.Argument(..., help="Text to speak aloud"),
    ) -> None:
        """Speak text using the system TTS (macOS say or espeak)."""
        composition = ClaudeloopComposition.current(ctx)
        if composition.platform() == "darwin" and composition.locator("say"):
            composition.run_process(["say", text], check=False)
            return
        if composition.locator("espeak"):
            composition.run_process(["espeak", text], check=False)
            return
        VoiceCmd._voice_hint()
        typer.echo("No TTS backend found (need macOS 'say' or 'espeak').", err=True)
        raise typer.Exit(code=1)
