# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from pathlib import Path

import typer

from vibey.bootstrap.claudeloop.services.bootstrap_ops import BootstrapOps
from vibey.cli.claudeloop.controllers.interfaces.chat_cmd_interface import ChatCmdInterface


class ChatCmd(ChatCmdInterface):
    """The module-level members that lived in `vibey.cli.claudeloop.controllers.chat_cmd`."""

    app = typer.Typer(help="Native chat/session metadata under .claudeloop/chats/")

    @staticmethod
    @app.command("list")
    def list_cmd() -> None:
        rows = BootstrapOps.chat_list(Path.cwd())
        if not rows:
            typer.echo("No chats.")
            return
        for row in rows:
            alias = row.get("alias") or row.get("session_id")
            flags = []
            if row.get("pinned"):
                flags.append("pinned")
            if row.get("unread"):
                flags.append("unread")
            suffix = f" ({', '.join(flags)})" if flags else ""
            typer.echo(f"{row.get('session_id')}  {alias}{suffix}")

    @staticmethod
    @app.command("show")
    def show(
        session_id: str = typer.Argument(..., help="Session id"),
    ) -> None:
        meta = BootstrapOps.chat_show(Path.cwd(), session_id)
        typer.echo(json.dumps(meta, indent=2))

    @staticmethod
    @app.command("rename")
    def rename(
        session_id: str = typer.Argument(..., help="Session id"),
        alias: str = typer.Argument(..., help="New alias"),
    ) -> None:
        meta = BootstrapOps.chat_rename(Path.cwd(), session_id, alias)
        typer.echo(f"Renamed {session_id} → {meta.get('alias')}")

    @staticmethod
    @app.command("delete")
    def delete(
        session_id: str = typer.Argument(..., help="Session id"),
    ) -> None:
        if BootstrapOps.chat_delete(Path.cwd(), session_id):
            typer.echo(f"Deleted chat metadata for {session_id}")
        else:
            typer.echo(f"No chat metadata for {session_id}", err=True)
            raise typer.Exit(code=1)

    @staticmethod
    @app.command("pin")
    def pin(
        session_id: str = typer.Argument(..., help="Session id"),
    ) -> None:
        BootstrapOps.chat_pin(Path.cwd(), session_id)
        typer.echo(f"Pinned {session_id}")

    @staticmethod
    @app.command("unpin")
    def unpin(
        session_id: str = typer.Argument(..., help="Session id"),
    ) -> None:
        BootstrapOps.chat_unpin(Path.cwd(), session_id)
        typer.echo(f"Unpinned {session_id}")

    @staticmethod
    @app.command("unread")
    def unread(
        session_id: str = typer.Argument(..., help="Session id"),
    ) -> None:
        BootstrapOps.chat_unread(Path.cwd(), session_id)
        typer.echo(f"Marked {session_id} unread")

    @staticmethod
    @app.command("read")
    def read_cmd(
        session_id: str = typer.Argument(..., help="Session id"),
    ) -> None:
        BootstrapOps.chat_read(Path.cwd(), session_id)
        typer.echo(f"Marked {session_id} read")

    @staticmethod
    @app.command("share")
    def share(
        session_id: str = typer.Argument(..., help="Session id"),
    ) -> None:
        result = BootstrapOps.chat_share(Path.cwd(), session_id)
        typer.echo(f"Share token: {result['share_token']}")
        typer.echo(f"Local share bundle: {result['bundle_path']}")
        typer.echo(
            "(Local export only — not a Claude.ai share link. Distribute the bundle yourself.)"
        )

    @staticmethod
    @app.command("project")
    def project(
        session_id: str = typer.Argument(..., help="Session id"),
        project_name: str = typer.Argument(..., help="Project label"),
    ) -> None:
        meta = BootstrapOps.chat_project(Path.cwd(), session_id, project_name)
        typer.echo(f"Set project for {session_id}: {meta.get('project')}")
