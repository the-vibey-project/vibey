# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Operator handlers against the in-memory app.

The handlers are thin, but the things they must get right -- creating a
project exactly once, answering through the shared service, staying a
no-op on unchanged input -- are all statements about persisted state, so
they are checked against the stores' real in-memory behaviour rather than a mock.
"""

import re
from pathlib import Path
from uuid import uuid4

import kopf
import pytest

from tests.fakes.app import InMemoryApp
from tests.fakes.k8s import InMemoryAppsApi
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.infrastructure.engine.contracts.operator_composition import OperatorComposition
from vibey.infrastructure.engine.controllers.handlers import Handlers


@pytest.fixture
def memory_app() -> InMemoryApp:
    return InMemoryApp()


def _memo(memory_app: InMemoryApp) -> kopf.Memo:
    return kopf.Memo(
        composition=OperatorComposition(open_app=memory_app.open_app, apps_client=InMemoryAppsApi)
    )


async def test_ensure_project_creates_once_and_is_a_no_op_thereafter(
    memory_app: InMemoryApp, tmp_path: Path
) -> None:
    """A reconcile loop calls this every interval. Without the status guard
    each pass would start another project against the same repository."""
    async with memory_app.open_app() as resources:
        spec = {"repo": str(tmp_path), "maxCycles": 2}
        first = await Handlers.ensure_project(
            resources, name="demo", spec=spec, known_project_id=None
        )
        second = await Handlers.ensure_project(
            resources, name="demo", spec=spec, known_project_id=str(first.project_id)
        )
    assert second.project_id == first.project_id


async def test_ensure_project_recreates_when_status_names_a_missing_project(
    memory_app: InMemoryApp,
    tmp_path: Path,
) -> None:
    """A stale id -- a database restored from before the project existed --
    must not wedge the operator into never creating anything again."""
    async with memory_app.open_app() as resources:
        project = await Handlers.ensure_project(
            resources,
            name="demo",
            spec={"repo": str(tmp_path)},
            known_project_id=str(uuid4()),
        )
    assert project.name == "demo"


async def test_creating_a_project_enqueues_its_design_interview(
    memory_app: InMemoryApp, tmp_path: Path
) -> None:
    async with memory_app.open_app() as resources:
        project = await Handlers.ensure_project(
            resources, name="demo", spec={"repo": str(tmp_path)}, known_project_id=None
        )
        depth = await resources.jobs.queue_depth(project.project_id)
    assert sum(depth.values()) == 1


async def test_spec_carries_budget_caps_into_project_config(
    memory_app: InMemoryApp, tmp_path: Path
) -> None:
    async with memory_app.open_app() as resources:
        project = await Handlers.ensure_project(
            resources,
            name="demo",
            spec={
                "repo": str(tmp_path),
                "maxCycleDollars": 5.0,
                "maxCycleTurns": 40,
                "engines": ["claudeloop"],
                "skillsContext": {"mode": "shadow", "budget": 4000},
            },
            known_project_id=None,
        )
        stored = await resources.projects.get(project.project_id)
    assert stored is not None
    assert stored.config["max_cycle_dollars"] == 5.0
    assert stored.config["max_cycle_turns"] == 40
    assert stored.config["engines"] == ["claudeloop"]
    assert stored.config["skills_context"] == {"mode": "shadow", "budget": 4000}
    with pytest.raises(ValueError, match="skillsContext must be an object"):
        Handlers._project_config("demo", {"skillsContext": "shadow"})


async def test_spec_carries_the_declared_gate_and_engine_environments(
    memory_app: InMemoryApp, tmp_path: Path
) -> None:
    """The CR declares what `vibey new` reads from vibey.toml: `spec.gates` and
    `spec.engineEnvironment` reach the record as `gates` and `engine_environment`."""
    async with memory_app.open_app() as resources:
        project = await Handlers.ensure_project(
            resources,
            name="demo",
            spec={
                "repo": str(tmp_path),
                "gates": {"timeout_seconds": 900, "env_allow": ["JAVA_HOME"]},
                "engineEnvironment": {"engines": {"claudeloop": ["GOOGLE_ACCESS_TOKEN"]}},
            },
            known_project_id=None,
        )
        stored = await resources.projects.get(project.project_id)
    assert stored is not None
    assert stored.config["gates"] == {"timeout_seconds": 900, "env_allow": ["JAVA_HOME"]}
    assert stored.config["engine_environment"] == {
        "engines": {"claudeloop": ["GOOGLE_ACCESS_TOKEN"]}
    }


async def test_spec_loop_profile_reaches_the_record_as_loop_profile(
    memory_app: InMemoryApp, tmp_path: Path
) -> None:
    """`spec.loopProfile` is vibey.toml's `[loop_profile]` (ADR-0139): without it a project in
    service mode cannot keep its isolation or engine environment."""
    async with memory_app.open_app() as resources:
        project = await Handlers.ensure_project(
            resources,
            name="demo",
            spec={"repo": str(tmp_path), "loopProfile": {"name": "hardened"}},
            known_project_id=None,
        )
        stored = await resources.projects.get(project.project_id)
    assert stored is not None
    assert stored.config["loop_profile"] == {"name": "hardened"}


@pytest.mark.parametrize(
    ("spec", "message"),
    [
        ({"loopProfile": "hardened"}, "spec.loopProfile must be an object"),
        ({"loopProfile": {"name": " "}}, "loop_profile.name must name"),
        ({"loopProfile": {"digest": "x"}}, "must hold `name` and nothing else"),
        ({"gates": "fast"}, "spec.gates must be an object"),
        ({"engineEnvironment": ["X"]}, "spec.engineEnvironment must be an object"),
        ({"gates": {"env_allow": ["VIBEY_PG_URL"]}}, "VIBEY_PG_URL can never be passed"),
        ({"engineEnvironment": {"allow": ["PGHOST"]}}, "PGHOST can never be passed"),
    ],
)
def test_a_malformed_or_forbidden_environment_in_the_spec_is_refused(
    spec: dict[str, object], message: str
) -> None:
    with pytest.raises(ValueError, match=re.escape(message)):
        Handlers._project_config("demo", spec)


async def test_answers_from_the_cr_go_through_the_shared_gate_service(
    memory_app: InMemoryApp, tmp_path: Path
) -> None:
    """The CR is a second entry point and must never become a second code
    path: the gate is answered by the same service `vibey answer` calls,
    and the answer is attributed to the operator."""
    async with memory_app.open_app() as resources:
        project = await Handlers.ensure_project(
            resources, name="demo", spec={"repo": str(tmp_path)}, known_project_id=None
        )
        gate = await resources.gates.raise_gate(
            project.project_id,
            None,
            HumanGateRequest(kind="question", prompt="which shape?", options=("a", "b")),
        )
        plan = await Handlers.apply_answers(
            resources,
            project_id=project.project_id,
            spec_answers={str(gate.gate_id): {"choice": "a"}},
        )
        answered = await resources.gates.get(gate.gate_id)

    assert plan.apply == ((gate.gate_id, {"choice": "a"}),)
    assert answered is not None
    assert answered.answer == {"choice": "a"}
    assert answered.answered_by == "operator"


async def test_reapplying_an_unchanged_cr_answers_nothing_twice(
    memory_app: InMemoryApp, tmp_path: Path
) -> None:
    async with memory_app.open_app() as resources:
        project = await Handlers.ensure_project(
            resources, name="demo", spec={"repo": str(tmp_path)}, known_project_id=None
        )
        gate = await resources.gates.raise_gate(
            project.project_id,
            None,
            HumanGateRequest(kind="question", prompt="q", options=()),
        )
        answers = {str(gate.gate_id): {"choice": "a"}}
        await Handlers.apply_answers(resources, project_id=project.project_id, spec_answers=answers)
        second = await Handlers.apply_answers(
            resources, project_id=project.project_id, spec_answers=answers
        )

    assert second.apply == ()
    assert second.ignored == ((str(gate.gate_id), "no open gate with that id"),)


async def test_open_gates_are_listed_oldest_first_and_exclude_answered(
    memory_app: InMemoryApp, tmp_path: Path
) -> None:
    async with memory_app.open_app() as resources:
        project = await Handlers.ensure_project(
            resources, name="demo", spec={"repo": str(tmp_path)}, known_project_id=None
        )
        first = await resources.gates.raise_gate(
            project.project_id, None, HumanGateRequest(kind="question", prompt="1", options=())
        )
        second = await resources.gates.raise_gate(
            project.project_id, None, HumanGateRequest(kind="approval", prompt="2", options=())
        )
        await resources.gates.answer(first.gate_id, answer={"choice": "x"}, answered_by="test")
        still_open = await resources.gates.open_for_project(project.project_id)

    assert [g.gate_id for g in still_open] == [second.gate_id]


async def test_status_reports_the_park_a_human_has_to_answer(
    memory_app: InMemoryApp, tmp_path: Path
) -> None:
    async with memory_app.open_app() as resources:
        project = await Handlers.ensure_project(
            resources, name="demo", spec={"repo": str(tmp_path)}, known_project_id=None
        )
        await resources.gates.raise_gate(
            project.project_id,
            None,
            HumanGateRequest(kind="budget_exhausted", prompt="grant more?", options=()),
        )
        status = await Handlers.build_status(resources, project_id=project.project_id)

    parked = next(c for c in status["conditions"] if c["type"] == "Parked")  # type: ignore[index,union-attr]
    assert parked["status"] == "True"
    assert parked["reason"] == "BudgetExhausted"


async def test_status_for_a_vanished_project_is_unknown_not_a_crash(
    memory_app: InMemoryApp,
) -> None:
    """The operator must keep reconciling other resources when one CR's
    project has been deleted out from under it."""
    async with memory_app.open_app() as resources:
        status = await Handlers.build_status(resources, project_id=uuid4())
    assert status["phase"] == "unknown"
    assert status["conditions"][0]["status"] == "Unknown"  # type: ignore[index]


async def test_on_create_patches_status_with_the_new_project(
    memory_app: InMemoryApp, tmp_path: Path
) -> None:
    patch_obj = kopf.Patch()
    await Handlers.on_create(
        spec={"repo": str(tmp_path)}, name="demo", patch=patch_obj, memo=_memo(memory_app)
    )
    assert patch_obj["status"]["phase"] == "design"
    assert patch_obj["status"]["projectId"]


async def test_reconcile_applies_answers_and_reports_the_ones_it_ignored(
    memory_app: InMemoryApp,
    tmp_path: Path,
) -> None:
    create_patch = kopf.Patch()
    await Handlers.on_create(
        spec={"repo": str(tmp_path)}, name="demo", patch=create_patch, memo=_memo(memory_app)
    )
    project_id = create_patch["status"]["projectId"]

    async with memory_app.open_app() as resources:
        from uuid import UUID

        gate = await resources.gates.raise_gate(
            UUID(project_id),
            None,
            HumanGateRequest(kind="question", prompt="q", options=()),
        )

    patch_obj = kopf.Patch()
    await Handlers.reconcile(
        spec={
            "repo": str(tmp_path),
            "answers": {str(gate.gate_id): {"choice": "a"}, "bogus": {}},
        },
        status={"projectId": project_id},
        name="demo",
        patch=patch_obj,
        memo=_memo(memory_app),
    )

    assert patch_obj["status"]["ignoredAnswers"] == [{"key": "bogus", "reason": "not a gate id"}]
    parked = next(c for c in patch_obj["status"]["conditions"] if c["type"] == "Parked")
    assert parked["status"] == "False"


async def test_reconcile_without_answers_leaves_no_ignored_key(
    memory_app: InMemoryApp, tmp_path: Path
) -> None:
    create_patch = kopf.Patch()
    await Handlers.on_create(
        spec={"repo": str(tmp_path)}, name="demo", patch=create_patch, memo=_memo(memory_app)
    )

    patch_obj = kopf.Patch()
    await Handlers.reconcile(
        spec={"repo": str(tmp_path)},
        status={"projectId": create_patch["status"]["projectId"]},
        name="demo",
        patch=patch_obj,
        memo=_memo(memory_app),
    )
    assert "ignoredAnswers" not in patch_obj["status"]


def _run_arguments(**options: str) -> tuple[object, object]:
    calls: list[dict[str, object]] = []
    Handlers.run(**options, runner=lambda **kwargs: calls.append(kwargs))
    (call,) = calls
    return call["namespace"], call["clusterwide"]


def test_run_delegates_to_kopf_cluster_wide_by_default() -> None:
    assert _run_arguments() == (None, True)


def test_run_scoped_to_one_namespace_is_not_cluster_wide() -> None:
    assert _run_arguments(namespace="vibey") == ("vibey", False)


async def test_a_gate_answered_elsewhere_mid_reconcile_is_reported_not_overwritten(
    memory_app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The compare-and-set, seen from the operator: it lists a gate as open, someone
    answers it first, and the operator's answer is refused and reported as ignored --
    the first answer stands."""
    async with memory_app.open_app() as resources:
        project = await Handlers.ensure_project(
            resources, name="demo", spec={"repo": str(tmp_path)}, known_project_id=None
        )
        gate = await resources.gates.raise_gate(
            project.project_id, None, HumanGateRequest(kind="question", prompt="q", options=())
        )
        stale = await resources.gates.open_for_project(project.project_id)
        await resources.gate_answers.answer(gate.gate_id, {"choice": "human"}, by="adam")

        async def _stale_listing(_project_id: object) -> object:
            return stale

        monkeypatch.setattr(resources.gates, "open_for_project", _stale_listing)
        plan = await Handlers.apply_answers(
            resources,
            project_id=project.project_id,
            spec_answers={str(gate.gate_id): {"choice": "operator"}},
        )
        settled = await resources.gates.get(gate.gate_id)

    assert plan.apply == ()
    assert plan.ignored == ((str(gate.gate_id), "answered elsewhere first, by adam"),)
    assert settled is not None
    assert settled.answer == {"choice": "human"}


async def test_the_operator_s_replay_of_an_answer_that_landed_is_a_no_op(
    memory_app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its request id is derived from the gate and the answer, so a reconcile that saw
    the gate open while its own earlier pass was landing replays, and is not refused."""
    async with memory_app.open_app() as resources:
        project = await Handlers.ensure_project(
            resources, name="demo", spec={"repo": str(tmp_path)}, known_project_id=None
        )
        gate = await resources.gates.raise_gate(
            project.project_id, None, HumanGateRequest(kind="question", prompt="q", options=())
        )
        stale = await resources.gates.open_for_project(project.project_id)
        answers = {str(gate.gate_id): {"choice": "a"}}
        await Handlers.apply_answers(resources, project_id=project.project_id, spec_answers=answers)

        async def _stale_listing(_project_id: object) -> object:
            return stale

        monkeypatch.setattr(resources.gates, "open_for_project", _stale_listing)
        again = await Handlers.apply_answers(
            resources, project_id=project.project_id, spec_answers=answers
        )

    assert again.apply == ((gate.gate_id, {"choice": "a"}),)
    assert again.ignored == ()


async def test_a_gate_that_cannot_be_answered_is_reported_and_the_rest_still_apply(
    memory_app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from vibey.domain.engine.models.wrong_phase import WrongPhase

    async with memory_app.open_app() as resources:
        project = await Handlers.ensure_project(
            resources, name="demo", spec={"repo": str(tmp_path)}, known_project_id=None
        )
        bad = await resources.gates.raise_gate(
            project.project_id, None, HumanGateRequest(kind="question", prompt="1", options=())
        )
        good = await resources.gates.raise_gate(
            project.project_id, None, HumanGateRequest(kind="question", prompt="2", options=())
        )
        real = resources.gate_answers.answer

        async def _refusing(gate_id, answer, **kwargs):  # type: ignore[no-untyped-def]
            if gate_id == bad.gate_id:
                raise WrongPhase("phase unknown here")
            return await real(gate_id, answer, **kwargs)

        monkeypatch.setattr(resources.gate_answers, "answer", _refusing)
        plan = await Handlers.apply_answers(
            resources,
            project_id=project.project_id,
            spec_answers={str(bad.gate_id): {"choice": "a"}, str(good.gate_id): {"choice": "b"}},
        )

    assert plan.apply == ((good.gate_id, {"choice": "b"}),)
    assert (str(bad.gate_id), "not answered: phase unknown here") in plan.ignored
