# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`qwenloop model bench <entry>`: bench a catalogue model and keep the dated evidence."""

from __future__ import annotations

import asyncio
import json
import platform
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import NoReturn

import typer

from vibey.application.qwenloop.services.interfaces.clock_interface import ClockInterface
from vibey.application.qwenloop.services.model_bench import ModelBench
from vibey.cli.qwenloop.services.interfaces.bench_server_interface import BenchServerInterface
from vibey.cli.qwenloop.services.interfaces.model_bench_command_interface import (
    ModelBenchCommandInterface,
)
from vibey.domain.qwenloop.services.interfaces.model_catalogue_interface import (
    ModelCatalogueInterface,
)
from vibey.domain.qwenloop.services.model_catalogue import ModelCatalogue
from vibey.infrastructure.qwenloop.repositories.evidence_log import EvidenceLog
from vibey.infrastructure.qwenloop.services.bench_script_loader import BenchScriptLoader
from vibey.infrastructure.qwenloop.services.repo_head_reader import RepoHeadReader
from vibey.infrastructure.qwenloop.services.system_clock import SystemClock


class ModelBenchCommand(ModelBenchCommandInterface):
    """Refuses everything it can before asking the model for a turn. A bench that fails part
    way records nothing: a partial bench is not evidence."""

    def __init__(
        self,
        *,
        server_for: Callable[[str], BenchServerInterface],
        catalogue: ModelCatalogueInterface | None = None,
        clock: ClockInterface | None = None,
        head_reader: RepoHeadReader | None = None,
    ) -> None:
        self._server_for = server_for
        self._catalogue = catalogue if catalogue is not None else ModelCatalogue()
        self._clock = clock if clock is not None else SystemClock()
        self._head_reader = head_reader if head_reader is not None else RepoHeadReader()

    def run(self, entry: str, *, turns: int, repo: Path, evidence_file: Path | None) -> None:
        try:
            model = self._catalogue.get(entry)
        except KeyError as exc:
            self._refuse(str(exc.args[0]), code=2)
        if model.ollama is None:
            self._refuse(
                f"entry {entry} has no Ollama tag; the bench attaches to a served endpoint", code=2
            )
        server = self._server_for(model.ollama.tag)
        try:
            script = BenchScriptLoader().load(repo)
            head = self._head_reader.read(repo) if evidence_file is not None else ""
        except (OSError, ValueError) as exc:
            self._refuse(str(exc), code=2)
        bench = ModelBench(server=server, clock=self._clock)
        try:
            asyncio.run(server.check())
            info = server.inspect(server.profile)
            if info is None:
                self._refuse("the endpoint describes no model", code=1)
            result = asyncio.run(bench.run(info, script, turns=turns))
        except (OSError, RuntimeError, ValueError) as exc:
            self._refuse(str(exc), code=1)
        for turn in result.turns:
            typer.echo(json.dumps(asdict(turn)))
        summary = bench.summary(result)
        typer.echo(json.dumps(summary))
        if evidence_file is not None:
            EvidenceLog().append(
                evidence_file,
                {
                    **summary,
                    "entry": entry,
                    "recorded": self._clock.now().date().isoformat(),
                    "machine": {"os": platform.system(), "arch": platform.machine()},
                    "repo_head": head,
                },
            )

    def _refuse(self, message: str, *, code: int) -> NoReturn:
        typer.echo(message, err=True)
        raise typer.Exit(code=code)
