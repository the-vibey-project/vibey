# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""`vibey test dead-letters`: the runs that gave no answer, with their evidence (sub-doctrine 8.e,
issue #734)."""

from __future__ import annotations

import functools
import json
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Annotated

import typer

from vibey.cli.engine.services.harness_operator_base import HarnessOperatorBase
from vibey.cli.engine.services.interfaces.harness_dead_letters_command_interface import (
    HarnessDeadLettersCommandInterface,
)
from vibey.domain.engine.services.test_harness_codec import TestHarnessCodec
from vibey.domain.engine.services.test_run_record_codec import TestRunRecordCodec


class HarnessDeadLettersCommand(HarnessOperatorBase, HarnessDeadLettersCommandInterface):
    def run(
        self,
        *,
        as_json: bool,
        include_answered: bool,
        config: Path | None,
        environ: Mapping[str, str],
    ) -> int:
        try:
            composition = self.open(config, environ)
            store = composition.store()
            letters = store.dead_letters(include_answered=include_answered)
            malformed = store.malformed()
        except (ValueError, OSError) as exc:
            return self.refuse("dead-letters", exc)
        if as_json:
            codec = TestRunRecordCodec(TestHarnessCodec())
            self._echo(json.dumps([codec.encode(letter) for letter in letters]))
            return 0
        for letter in letters:
            answered = " (answered)" if store.is_answered(letter.run_id) else ""
            self._echo(
                f"{letter.run_id} {letter.outcome.value} {letter.dead_lettered_at.isoformat()} "
                f"{letter.cwd} {' '.join(letter.selection.argv)} — {letter.reason}{answered}"
            )
        if malformed:
            where = composition.settings.state_dir / "malformed"
            self._echo(f"malformed messages: {len(malformed)} in {where}")
        return 0

    @classmethod
    @functools.cache
    def shared(cls) -> HarnessDeadLettersCommand:
        return HarnessDeadLettersCommand()

    @staticmethod
    @HarnessOperatorBase.test_app.command("dead-letters")
    def dead_letters_cmd(
        ctx: typer.Context,
        as_json: Annotated[bool, typer.Option("--json", help="Print a JSON list.")] = False,
        include_answered: Annotated[
            bool, typer.Option("--all", help="Include the answered ones.")
        ] = False,
        config: Annotated[
            Path | None, typer.Option("--config", help="The vibey.toml to read.")
        ] = None,
    ) -> None:
        """The runs set aside without an answer, with their evidence."""
        command = ctx.find_object(HarnessDeadLettersCommand) or HarnessDeadLettersCommand.shared()
        raise typer.Exit(
            command.run(
                as_json=as_json,
                include_answered=include_answered,
                config=config,
                environ=os.environ,
            )
        )
