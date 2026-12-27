# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""`vibey test requeue`: the grant that answers a parked run, given by a person and never by an
automatic retry (sub-doctrine 8.e, ADR-0045 section 9, issue #734)."""

from __future__ import annotations

import asyncio
import functools
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Annotated
from uuid import UUID

import typer

from vibey.bootstrap.engine.services.interfaces.harness_composition_interface import (
    HarnessCompositionInterface,
)
from vibey.cli.engine.services.harness_operator_base import HarnessOperatorBase
from vibey.cli.engine.services.harness_run_report import HarnessRunReport
from vibey.cli.engine.services.interfaces.harness_operator_command_interface import (
    HarnessRequeueCommandInterface,
)
from vibey.domain.engine.models.dead_letter import DeadLetter
from vibey.domain.engine.models.dead_letter_answer import DeadLetterAnswer
from vibey.domain.engine.models.test_run_result import TestRunResult
from vibey.infrastructure.engine.models.test_harness_not_configured import (
    TestHarnessNotConfigured,
)


class HarnessRequeueCommand(HarnessOperatorBase, HarnessRequeueCommandInterface):
    def run(
        self,
        *,
        run_id: str,
        wait_seconds: int | None,
        full_output: bool,
        config: Path | None,
        environ: Mapping[str, str],
    ) -> int:
        env = dict(environ)
        if wait_seconds is not None:
            env["VIBEY_HARNESS_WAIT_SECONDS"] = str(wait_seconds)
        try:
            composition = self.open(config, env)
            store = composition.store()
            letter = self._find(composition, run_id)
            if letter is None:
                return self.refuse("requeue", f"no dead letter {run_id}")
            if store.is_answered(letter.run_id):
                return self.refuse("requeue", f"dead letter {run_id} is already answered")
            result = asyncio.run(self._requeue(composition, letter, env))
        except (ValueError, OSError, TestHarnessNotConfigured) as exc:
            return self.refuse("requeue", exc)
        report = HarnessRunReport()
        self._echo(
            report.render(
                result,
                announcement=composition.announcement,
                full_log=self._log(result) if full_output else None,
            )
        )
        return report.exit_code(result)

    def _find(self, composition: HarnessCompositionInterface, run_id: str) -> DeadLetter | None:
        try:
            wanted = UUID(run_id)
        except ValueError:
            return None
        found: DeadLetter | None = composition.store().dead_letter_by_run(wanted)
        return found

    async def _requeue(
        self,
        composition: HarnessCompositionInterface,
        letter: DeadLetter,
        env: Mapping[str, str],
    ) -> TestRunResult:
        try:
            for name in letter.env_names:
                if name not in env:
                    self._echo(f"warning: {name} is not set in this environment", err=True)
            # Chosen first: a harness that cannot run must leave the letter unanswered.
            client = await composition.client()
            request = await composition.builder().build(
                cwd=Path(letter.cwd),
                argv=letter.selection.argv,
                gates=letter.selection.gates,
                fresh=False,
                grant=True,
                environ=env,
            )
            if letter.record is not None and request.environment != letter.record.environment:
                self._echo(
                    "warning: the environment differs from the dead-lettered run's; "
                    "this is a new key",
                    err=True,
                )
            composition.store().answer_dead_letter(
                DeadLetterAnswer(
                    run_id=letter.run_id,
                    answered_by=composition.requester,
                    answered_at=composition.clock.now(),
                    requeued_request_id=request.request_id,
                )
            )
            answered: TestRunResult = await client.submit(request)
            return answered
        finally:
            await composition.aclose()

    def _log(self, result: TestRunResult) -> str | None:
        if result.log_path is None or not Path(result.log_path).is_file():
            return None
        return Path(result.log_path).read_text(errors="replace")

    @classmethod
    @functools.cache
    def shared(cls) -> HarnessRequeueCommand:
        return HarnessRequeueCommand()

    @staticmethod
    @HarnessOperatorBase.test_app.command("requeue")
    def requeue_cmd(
        ctx: typer.Context,
        run_id: Annotated[str, typer.Argument(help="The dead-lettered run.")],
        wait_seconds: Annotated[
            int | None, typer.Option("--wait-seconds", help="How long to wait for the run.")
        ] = None,
        full_output: Annotated[
            bool, typer.Option("--full-output", help="Print the whole log, not its tail.")
        ] = False,
        config: Annotated[
            Path | None, typer.Option("--config", help="The vibey.toml to read.")
        ] = None,
    ) -> None:
        """Run a dead-lettered request again, with the grant that answers its park."""
        command = ctx.find_object(HarnessRequeueCommand) or HarnessRequeueCommand.shared()
        raise typer.Exit(
            command.run(
                run_id=run_id,
                wait_seconds=wait_seconds,
                full_output=full_output,
                config=config,
                environ=os.environ,
            )
        )
