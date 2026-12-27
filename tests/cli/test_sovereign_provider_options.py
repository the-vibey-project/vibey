# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`--provider gptossloop` end to end through the CLI, with no paid credential in reach.

The local model is an in-memory HTTP server that answers like Ollama's chat API, handed to
the CLI as `CliComposition.local_http`, over the in-memory app: these exercise the shared
client's actual transport, the environment it is configured from, and the jobs the worker
leaves behind.
"""

import asyncio
import json
from pathlib import Path
from uuid import UUID

import pytest
from click.testing import Result
from typer.testing import CliRunner

from tests.cli import ops_support as ops
from tests.fakes.app import InMemoryApp
from tests.fakes.http import InMemoryHttpServer
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.services.build_kickoff import BuildKickoff
from vibey.application.engine.services.project_kickoff import ProjectKickoff
from vibey.cli.engine.controllers.main import Main
from vibey.domain.engine.models.acceptance_criterion import AcceptanceCriterion
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.design_spec import DesignSpec
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.sovereign_model import SovereignModel

runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"})

#: Every credential a paid engine could reach for. The sovereign path must not need one.
PAID_CREDENTIALS = (
    "ANTHROPIC_API_KEY",
    "ANTHROPIC_AUTH_TOKEN",
    "OPENAI_API_KEY",
    "AZURE_OPENAI_API_KEY",
    "CODEX_API_KEY",
)

PLAN = {
    "items": [
        {
            "item_id": "ws",
            "title": "greet() end to end",
            "acceptance_ids": ["AC-1"],
            "depends_on": [],
            "est_effort": "standard",
            "files_touched_hint": ["greeter.py", "tests/test_greeter.py"],
            "verification": {
                "commands": ["python -m pytest -q tests"],
                "criteria_checked": ["AC-1"],
            },
        },
        {
            "item_id": "polite-greeting",
            "title": "greet politely",
            "acceptance_ids": ["AC-2"],
            "depends_on": ["ws"],
            "est_effort": "low",
            "files_touched_hint": ["greeter.py"],
            "verification": {
                "commands": ["python -m pytest -q tests -k polite"],
                "criteria_checked": ["AC-2"],
            },
        },
    ]
}


OLLAMA = "http://ollama.test:11434"


@pytest.fixture
def app() -> InMemoryApp:
    return InMemoryApp()


def _ollama(answer: dict[str, object]) -> InMemoryHttpServer:
    """Answers `/api/chat` on `OLLAMA` the way Ollama does."""
    server = InMemoryHttpServer()
    server.route("POST", f"{OLLAMA}/api/chat", body={"message": {"content": json.dumps(answer)}})
    return server


def _invoke(app: InMemoryApp, args: list[str], server: InMemoryHttpServer | None = None) -> Result:
    """With no server given, any request to the local model is an unreachable one."""
    return ops.invoke(app, args, local_http=server or InMemoryHttpServer())


def _jobs(app: InMemoryApp, project_id: UUID) -> list[JobRecord]:
    store = app.factory.persistence.jobs.store
    return [job for job in store.jobs.values() if job.project_id == project_id]


@pytest.fixture
def _sovereign_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """No paid credential, and no inherited Ollama or evidence settings."""
    for name in (
        *PAID_CREDENTIALS,
        "VIBEY_OLLAMA_URL",
        "VIBEY_OLLAMA_MODEL",
        "VIBEY_OLLAMA_TIMEOUT",
        "VIBEY_EVIDENCE_DIR",
        "VIBEY_FEATURE_GPTOSSLOOP",
        "VIBEY_FEATURE_QWENLOOP",
        "VIBEY_FEATURE_CLAUDELOOP_LOCAL",
    ):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def _no_engines_installed(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The worker's startup preflight finds no engine binary, so it spawns none."""
    monkeypatch.setenv("PATH", str(tmp_path / "no-engines"))


def _turns(app: InMemoryApp, project_id: UUID) -> list[tuple[str, str]]:
    """The project's ledgered turns, as (kind, engine), oldest first (#634)."""
    return [
        (event.kind.value, event.engine_id.value)
        for event in app.factory.persistence.ledger.events
        if event.project_id == project_id
        and event.kind.value in ("TurnRequested", "TurnCompleted")
        and event.engine_id is not None
    ]


_ONE_TURN = [("TurnRequested", "gptossloop"), ("TurnCompleted", "gptossloop")]


def _spec() -> DesignSpec:
    return DesignSpec(
        objective="a greeter",
        constraints=(),
        non_goals=(),
        criteria=tuple(
            AcceptanceCriterion(
                criterion_id=criterion_id,
                given="a name",
                when="greet runs",
                then="a greeting returns",
                fit="exact match",
            )
            for criterion_id in ("AC-1", "AC-2")
        ),
        nfrs=(),
        walking_skeleton="greet() end to end",
    )


async def _seed_decompose(app: InMemoryApp, tmp_path: Path) -> UUID:
    async with app.open_app() as resources:
        project = await resources.projects.create("sovereign", tmp_path, max_cycles=1, config={})
        await resources.design_specs.save(project.project_id, project.cycle, _spec())
        await BuildKickoff.enqueue_build_decompose(resources.jobs, project)
        return project.project_id


async def _seed_research(app: InMemoryApp, tmp_path: Path) -> UUID:
    async with app.open_app() as resources:
        project = await resources.projects.create(
            "sovereign-research", tmp_path, max_cycles=1, config={}
        )
        project = await resources.projects.transition(
            project.project_id, expected=Phase.INTAKE, to=Phase.DESIGN
        )
        await resources.jobs.enqueue(
            EnqueueRequest(
                project_id=project.project_id,
                cycle=project.cycle,
                phase=Phase.DESIGN,
                kind="design.research",
                idempotency_key=Job.idempotency_key(
                    project.project_id, project.cycle, "design.research", "prior-art"
                ),
                payload={"topic": "prior-art"},
            )
        )
        return project.project_id


@pytest.mark.usefixtures("_sovereign_env", "_no_engines_installed")
def test_the_worker_decomposes_on_the_local_model(
    app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """DECOMPOSE on `--provider gptossloop` asks the local model, under the spec's own
    criterion ids as a grammar, and fans out items whose verify gates have something to
    run -- where the scripted fake it replaces left every command list empty."""
    project_id = asyncio.run(_seed_decompose(app, tmp_path))

    server = _ollama(PLAN)
    monkeypatch.setenv("VIBEY_OLLAMA_URL", OLLAMA + "/")
    res = _invoke(
        app,
        ["worker", "--once", "--provider", "gptossloop", "--ollama-model", "sovereign:test"],
        server,
    )

    assert res.exit_code == 0, res.output
    assert "processed one job" in res.output
    assert [seen.url for seen in server.requests] == [f"{OLLAMA}/api/chat"]
    request = server.json(0)
    assert request["model"] == "sovereign:test"
    assert request["format"] == "json"
    assert _turns(app, project_id) == _ONE_TURN

    implement = {
        job.work_item_id: job.payload
        for job in _jobs(app, project_id)
        if job.kind == "build.implement"
    }
    assert set(implement) == {"ws", "polite-greeting"}
    assert list(implement["ws"]["verification"]["commands"]) == ["python -m pytest -q tests"]
    assert list(implement["polite-greeting"]["verification"]["criteria_checked"]) == ["AC-2"]


@pytest.mark.usefixtures("_sovereign_env", "_no_engines_installed")
def test_an_invalid_plan_leaves_nothing_enqueued(
    app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Never a partial plan: a plan with an unmapped criterion is refused whole, and no
    build.implement job exists for any part of it."""
    project_id = asyncio.run(_seed_decompose(app, tmp_path))
    partial = {"items": [PLAN["items"][0]]}  # type: ignore[index]

    server = _ollama(partial)
    monkeypatch.setenv("VIBEY_OLLAMA_URL", OLLAMA)
    res = _invoke(app, ["worker", "--once", "--provider", "gptossloop"], server)

    assert res.exit_code == 0, res.output
    assert server.json(0)["model"] == SovereignModel.default_sovereign_tag()
    (job,) = _jobs(app, project_id)
    assert job.kind == "build.decompose"
    assert job.last_error is not None
    assert "AC-2" in str(job.last_error["detail"])


@pytest.mark.usefixtures("_sovereign_env")
def test_research_without_evidence_parks_a_research_evidence_gate(
    app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The research floor, reached loudly and once through the real worker: one attempt,
    a gate that asks for the reading by name, and no retry loop behind it."""
    project_id = asyncio.run(_seed_research(app, tmp_path))

    res = _invoke(app, ["work", str(project_id), "--provider", "gptossloop"])

    assert res.exit_code == 0, res.output
    assert "processed one job" in res.output
    (job,) = _jobs(app, project_id)
    assert job.state.value == "awaiting_human"
    # Parked, not failed: no failure is recorded, and the park refunds the claim, so the
    # retry after the human supplies the reading is not charged against the job's bound.
    assert job.last_error is None
    assert job.attempts == 0
    store = app.factory.persistence.jobs.store
    (gate,) = [gate for gate in store.gates.values() if gate.job_id == job.id]
    assert gate.kind == "research_evidence"
    assert "'prior-art'" in gate.prompt
    assert "`prior-art.md`" in gate.prompt
    assert "VIBEY_EVIDENCE_DIR" in gate.prompt

    # The gate is a way forward, not a dead end: supply the reading, answer the way the
    # prompt says, and the same job runs again and records the operator's source.
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    (evidence / "prior-art.md").write_text(
        "source: https://example.test/greeters\n\nGreeters greet.", encoding="utf-8"
    )
    answered = _invoke(app, ["answer", str(gate.gate_id), "--raw", "{}"])
    assert answered.exit_code == 0, answered.output

    summary = {"title": "Prior art", "content": "Greeters greet."}
    server = _ollama(summary)
    monkeypatch.setenv("VIBEY_OLLAMA_URL", OLLAMA)
    monkeypatch.setenv("VIBEY_EVIDENCE_DIR", str(evidence))
    rerun = _invoke(app, ["work", str(project_id), "--provider", "gptossloop"], server)

    assert rerun.exit_code == 0, rerun.output
    assert "processed one job" in rerun.output
    assert "Greeters greet." in str(server.json(0)["messages"])
    (done,) = _jobs(app, project_id)
    assert done.state.value == "succeeded"
    (recorded,) = [
        event
        for event in app.factory.persistence.ledger.events
        if event.job_id == job.id and not event.kind.value.startswith("Job")
    ]
    assert recorded.engine_id is not None and recorded.engine_id.value == "gptossloop"
    assert recorded.provenance.value == "untrusted"
    assert recorded.payload["source"] == "https://example.test/greeters"


def test_work_defaults_to_claudeloop_once_a_local_engine_is_on(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """With a local engine switched on and no --provider, DESIGN still runs on the Claude
    Code CLI: the default is claudeloop, and a local engine never changes the default."""
    monkeypatch.setenv("VIBEY_FEATURE_CLAUDELOOP_LOCAL", "1")

    assert Main._resolve_provider(None) == "claudeloop"


@pytest.mark.usefixtures("_sovereign_env")
def test_an_explicit_provider_beats_the_sovereign_default_on_work(
    app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VIBEY_FEATURE_QWENLOOP", "1")
    project_id = asyncio.run(_seed_research(app, tmp_path))

    res = _invoke(app, ["work", str(project_id), "--provider", "scripted"])

    assert res.exit_code == 0, res.output
    (job,) = _jobs(app, project_id)
    assert job.state.value == "succeeded"


def test_the_deleted_opencode_provider_is_refused_on_work(app: InMemoryApp, tmp_path: Path) -> None:
    """The OpenCode provider was deleted with its engine (sub-doctrine 8.b)."""
    project_id = asyncio.run(_seed_research(app, tmp_path))
    res = _invoke(app, ["work", str(project_id), "--provider", "opencode"])
    assert res.exit_code != 0
    assert "provider must be 'scripted', 'claudeloop', or 'gptossloop'" in res.output


INVENTORY = {
    "surfaces": [
        {
            "screen_id": "greet",
            "name": "Greet",
            "action": "create",
            "responsive_states": ["mobile"],
            "accessibility_requirements": ["keyboard navigable"],
            "media_manifest": [{"asset_key": "hero", "modality": "image", "prompt": "a wave"}],
        }
    ]
}


async def _seed_visual(app: InMemoryApp, tmp_path: Path) -> UUID:
    async with app.open_app() as resources:
        project = await resources.projects.create("visual", tmp_path, max_cycles=1, config={})
        project = await resources.projects.transition(
            project.project_id, expected=Phase.INTAKE, to=Phase.VISUAL_DESIGN
        )
        await resources.jobs.enqueue(
            EnqueueRequest(
                project_id=project.project_id,
                cycle=project.cycle,
                phase=Phase.VISUAL_DESIGN,
                kind="visual.inventory",
                idempotency_key=Job.idempotency_key(
                    project.project_id, project.cycle, "visual.inventory", "all"
                ),
                payload={},
            )
        )
        return project.project_id


def _inventory_state(app: InMemoryApp, project_id: UUID) -> str:
    (job,) = [job for job in _jobs(app, project_id) if job.kind == "visual.inventory"]
    return job.state.value


@pytest.mark.usefixtures("_sovereign_env")
@pytest.mark.parametrize("flag", [[], ["--provider", "claudeloop"], ["--provider", "gptossloop"]])
def test_work_runs_the_visual_inventory_on_the_local_model(
    app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, flag: list[str]
) -> None:
    """8.b: every provider but scripted derives the screen inventory on the local model."""
    project_id = asyncio.run(_seed_visual(app, tmp_path))

    server = _ollama(INVENTORY)
    monkeypatch.setenv("VIBEY_OLLAMA_URL", OLLAMA)
    res = _invoke(app, ["work", str(project_id), *flag, "--ollama-model", "picked:model"], server)

    assert res.exit_code == 0, res.output
    assert [server.json(i)["model"] for i in range(len(server.requests))] == ["picked:model"]
    assert _inventory_state(app, project_id) == "succeeded"


@pytest.mark.usefixtures("_sovereign_env")
def test_work_with_the_scripted_provider_never_calls_the_model(
    app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project_id = asyncio.run(_seed_visual(app, tmp_path))

    server = _ollama(INVENTORY)
    monkeypatch.setenv("VIBEY_OLLAMA_URL", OLLAMA)
    res = _invoke(app, ["work", str(project_id), "--provider", "scripted"], server)

    assert res.exit_code == 0, res.output
    assert server.requests == []
    assert _inventory_state(app, project_id) == "succeeded"


@pytest.mark.usefixtures("_sovereign_env", "_no_engines_installed")
def test_worker_runs_the_visual_inventory_on_the_local_model(
    app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project_id = asyncio.run(_seed_visual(app, tmp_path))

    server = _ollama(INVENTORY)
    monkeypatch.setenv("VIBEY_OLLAMA_URL", OLLAMA)
    res = _invoke(app, ["worker", "--once", "--provider", "gptossloop"], server)

    assert res.exit_code == 0, res.output
    assert len(server.requests) == 1
    assert _inventory_state(app, project_id) == "succeeded"


@pytest.mark.usefixtures("_sovereign_env")
def test_work_refuses_a_non_http_ollama_endpoint(
    app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project_id = asyncio.run(_seed_research(app, tmp_path))
    monkeypatch.setenv("VIBEY_OLLAMA_URL", "file:///etc/passwd")
    res = _invoke(app, ["work", str(project_id), "--provider", "gptossloop"])
    assert res.exit_code == 3, res.output
    assert "VIBEY_OLLAMA_URL" in res.output
    assert "http(s) URL with a host" in res.output


@pytest.mark.usefixtures("_sovereign_env", "_no_engines_installed")
def test_worker_refuses_a_non_http_ollama_endpoint(
    app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    asyncio.run(_seed_decompose(app, tmp_path))
    monkeypatch.setenv("VIBEY_OLLAMA_URL", "ftp://127.0.0.1:11434")
    res = _invoke(app, ["worker", "--once", "--provider", "gptossloop"])
    assert res.exit_code == 3, res.output
    assert "VIBEY_OLLAMA_URL" in res.output


@pytest.mark.usefixtures("_sovereign_env")
def test_work_passes_the_chosen_model_to_the_design_provider(
    app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`--ollama-model` reaches the client `vibey work` builds; the question batch goes to
    the named model on the configured server."""
    answer = {
        "questions": [{"question_id": "q1", "text": "why?", "default": "x", "blocking": False}]
    }

    async def seed() -> UUID:
        async with app.open_app() as resources:
            project = await resources.projects.create(
                "model-pick", tmp_path, max_cycles=1, config={}
            )
            await ProjectKickoff.enqueue_design_interview(
                projects=resources.projects, jobs=resources.jobs, project_id=project.project_id
            )
            return project.project_id

    project_id = asyncio.run(seed())
    server = _ollama(answer)
    monkeypatch.setenv("VIBEY_OLLAMA_URL", OLLAMA)
    res = _invoke(
        app,
        ["work", str(project_id), "--provider", "gptossloop", "--ollama-model", "picked:1"],
        server,
    )

    assert res.exit_code == 0, res.output
    assert [server.json(i)["model"] for i in range(len(server.requests))] == ["picked:1"]
    assert _turns(app, project_id) == _ONE_TURN


def test_both_commands_document_the_model_option() -> None:
    for command in ("work", "worker"):
        res = runner.invoke(Main.app, [command, "--help"])
        assert res.exit_code == 0
        assert "--ollama-model" in res.output
        assert "VIBEY_OLLAMA_MODEL" in res.output


def test_work_defaults_to_claudeloop_with_no_local_switch() -> None:
    """The default provider is the Claude Code CLI; no local engine needs to be on."""
    assert Main._resolve_provider(None) == "claudeloop"


def test_the_unknown_provider_message_names_every_provider() -> None:
    from vibey.cli.engine.controllers.main import Main

    assert Main._UNKNOWN_PROVIDER == "provider must be 'scripted', 'claudeloop', or 'gptossloop'"
    assert all(f"'{name}'" in Main._UNKNOWN_PROVIDER for name in Main._PROVIDERS)


def test_work_names_every_provider_when_the_provider_is_unknown(
    app: InMemoryApp, tmp_path: Path
) -> None:
    project_id = asyncio.run(_seed_research(app, tmp_path))

    res = _invoke(app, ["work", str(project_id), "--provider", "bogus"])

    assert res.exit_code != 0
    assert "provider must be 'scripted', 'claudeloop', or 'gptossloop'" in res.output
