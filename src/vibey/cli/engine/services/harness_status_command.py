# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""`vibey test status`: who holds the machine's lock, what runs and what was answered
(sub-doctrines 8.e and 10.f, issue #734)."""

from __future__ import annotations

import functools
import json
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Annotated, Final

import typer

from vibey.cli.engine.services.harness_operator_base import HarnessOperatorBase
from vibey.cli.engine.services.interfaces.harness_operator_command_interface import (
    HarnessStatusCommandInterface,
)
from vibey.domain.engine.services.test_harness_codec import TestHarnessCodec
from vibey.domain.engine.services.test_run_record_codec import TestRunRecordCodec


class HarnessStatusCommand(HarnessOperatorBase, HarnessStatusCommandInterface):
    RECENT: Final = 10

    def run(self, *, as_json: bool, config: Path | None, environ: Mapping[str, str]) -> int:
        try:
            composition = self.open(config, environ)
            holder = composition.lock().holder()
            store = composition.store()
            running = store.running()
            recent = store.recent_answers(self.RECENT)
        except (ValueError, OSError) as exc:
            return self.refuse("status", exc)
        if as_json:
            message = TestHarnessCodec()
            record = TestRunRecordCodec(message)
            self._echo(
                json.dumps(
                    {
                        "holder": holder,
                        "running": [record.encode(item) for item in running],
                        "recent": [message.encode(item) for item in recent],
                    }
                )
            )
            return 0
        self._echo(self._holder_line(holder))
        for item in running:
            self._echo(
                f"running: run {item.run_id} key {item.key[:12]} cwd {item.cwd} "
                f"argv {' '.join(item.selection.argv)}"
            )
        for answer in recent:
            outcome = answer.outcome.value if answer.outcome else "-"
            self._echo(
                f"recent: {answer.status.value} {outcome} run {answer.run_id or '-'} "
                f"key {answer.key[:12] if answer.key else '-'} {answer.backend}"
            )
        return 0

    def _holder_line(self, holder: Mapping[str, object] | None) -> str:
        if holder is None:
            return "holder: none"
        alive = "unknown"
        if "alive" in holder:
            alive = "alive" if holder["alive"] else "dead"
        return (
            f"holder: pid {holder.get('pid')} ({alive}) "
            f"request {holder.get('request_id') or '-'} since {holder.get('since') or '-'} "
            f"— stop it with: kill {holder.get('pid')}"
        )

    @classmethod
    @functools.cache
    def shared(cls) -> HarnessStatusCommand:
        return HarnessStatusCommand()

    @staticmethod
    @HarnessOperatorBase.test_app.command("status")
    def status_cmd(
        ctx: typer.Context,
        as_json: Annotated[bool, typer.Option("--json", help="Print one JSON object.")] = False,
        config: Annotated[
            Path | None, typer.Option("--config", help="The vibey.toml to read.")
        ] = None,
    ) -> None:
        """Who holds the machine's test lock, what is running and what was answered."""
        command = ctx.find_object(HarnessStatusCommand) or HarnessStatusCommand.shared()
        raise typer.Exit(command.run(as_json=as_json, config=config, environ=os.environ))
