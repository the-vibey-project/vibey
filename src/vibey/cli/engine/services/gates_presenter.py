# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
import textwrap
from collections.abc import Mapping, Sequence
from datetime import UTC
from uuid import UUID

from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.cli.engine.services.gate_answers import GateAnswers
from vibey.cli.engine.services.gates import Gates
from vibey.cli.engine.services.interfaces.gate_answer_commands_interface import (
    GateAnswerCommandsInterface,
)
from vibey.cli.engine.services.interfaces.gates_presenter_interface import GatesPresenterInterface


class GatesPresenter(GatesPresenterInterface):
    """Renders open gates as numbered paragraphs for a person, or as JSON for a program."""

    def __init__(
        self,
        *,
        answers: GateAnswerCommandsInterface = GateAnswers.gate_answers(),
        width: int = Gates.DEFAULT_PROMPT_WIDTH,
    ) -> None:
        self._answers = answers
        self._width = width

    def gates(
        self,
        gates: Sequence[HumanGateRecord],
        names: Mapping[UUID, str],
        *,
        scope: str | None = None,
    ) -> list[str]:
        where = "" if scope is None else f" for project {scope}"
        if not gates:
            return [f"no open gates{where}: nothing is waiting for your answer"]
        count = len(gates)
        lines = [
            f"{count} open gate{'' if count == 1 else 's'}{where}, oldest first -- each is a "
            "job waiting for your answer:"
        ]
        for number, gate in enumerate(gates, start=1):
            lines += ["", *self._gate(number, gate, names[gate.project_id])]
        return lines

    def gates_json(self, gates: Sequence[HumanGateRecord], names: Mapping[UUID, str]) -> str:
        return json.dumps(
            {"gates": [self._record(gate, names[gate.project_id]) for gate in gates]}, indent=2
        )

    def _gate(self, number: int, gate: HumanGateRecord, name: str) -> list[str]:
        indent = " " * (len(str(number)) + 2)
        raised = gate.raised_at.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")
        lines = [
            f"{number}. {name}: {gate.kind} gate, raised {raised}",
            *self._paragraph(gate.prompt, indent),
            f"{indent}answer with: {self._answers.command(gate)}",
        ]
        note = self._answers.rule(gate.kind).fill_in(gate)
        if note is not None:
            lines.append(f"{indent}(replace {note} before you run it)")
        return lines

    def _paragraph(self, prompt: str, indent: str) -> list[str]:
        """The prompt under `indent`, its own lines kept (blank ones dropped): runs of spaces
        inside a line become one, and each is wrapped without splitting a word, so a list
        stays a list and a URL or an id survives."""
        lines: list[str] = []
        for line in prompt.splitlines():
            text = " ".join(line.split())
            if not text:
                continue
            margin = indent + line[: len(line) - len(line.lstrip())]
            lines += textwrap.wrap(
                text,
                width=self._width,
                initial_indent=margin,
                subsequent_indent=margin,
                break_long_words=False,
                break_on_hyphens=False,
            )
        return lines or [f"{indent}(no prompt)"]

    def _record(self, gate: HumanGateRecord, name: str) -> dict[str, object]:
        return {
            "gate_id": str(gate.gate_id),
            "project_id": str(gate.project_id),
            "project_name": name,
            "job_id": str(gate.job_id) if gate.job_id is not None else None,
            "kind": gate.kind,
            "prompt": gate.prompt,
            "options": list(gate.options),
            "default_answer": gate.default_answer,
            "raised_at": gate.raised_at.isoformat(),
            "timeout_at": gate.timeout_at.isoformat() if gate.timeout_at is not None else None,
            "answer_with": self._answers.command(gate),
        }
