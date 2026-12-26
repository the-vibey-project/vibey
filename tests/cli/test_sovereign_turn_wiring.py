# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every local-model client the CLI builds ledgers its turns (#634, sub-doctrine 7.c)."""

import ast
import inspect
from pathlib import Path

from tests.fakes.http import ScriptedOllamaTransport
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.projects import InMemoryProjectRepository
from vibey.cli.engine.controllers.main import Main
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.infrastructure.engine.services.ollama_chat_client import OllamaChatClient


def test_every_local_model_client_the_cli_builds_ledgers_its_turns() -> None:
    tree = ast.parse(Path(inspect.getfile(Main)).read_text(encoding="utf-8"))
    built = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in {"from_environment", "OllamaChatClient"}
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "OllamaChatClient"
    ]

    assert len(built) >= 2
    assert all("turns" in {keyword.arg for keyword in call.keywords} for call in built)


async def test_the_turn_recorder_is_bound_to_the_project_and_its_engine(
    tmp_path: Path,
) -> None:
    ledger = InMemoryLedgerRepository(projects=None)
    projects = InMemoryProjectRepository()
    record = await projects.create("turns", tmp_path, max_cycles=1, config={})
    await projects.transition(record.project_id, expected=Phase.INTAKE, to=Phase.DESIGN)
    transport = ScriptedOllamaTransport(
        {"message": {"content": '{"questions": []}'}, "eval_count": 2}
    )
    client = OllamaChatClient(
        transport=transport,
        turns=Main._sovereign_turns(ledger=ledger, projects=projects, project_id=record.project_id),
    )

    await client.ask("system", "user", "json")

    events = [
        event
        for event in await ledger.all_for_project(record.project_id)
        if event.kind in {EventKind.TURN_REQUESTED, EventKind.TURN_COMPLETED}
    ]
    assert [event.kind for event in events] == [
        EventKind.TURN_REQUESTED,
        EventKind.TURN_COMPLETED,
    ]
    assert {event.engine_id for event in events} == {EngineId.GPTOSSLOOP}
    assert {event.project_id for event in events} == {record.project_id}
