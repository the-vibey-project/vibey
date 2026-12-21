# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`visual.media.generate` / `visual.media.poll` (plan sections 14.2-14.3)."""

from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from tests.application.fakes import FakeJobRepository, make_job
from tests.application.media_fakes import (
    NOW,
    REFUSED,
    UNAVAILABLE,
    FakeAssets,
    FakeBudget,
    FakeCatalog,
    FakeClock,
    FakeCursors,
    FakeGates,
    FakeInventories,
    FakeProjects,
    FakePrompts,
    FakeProvider,
    FakeSpend,
    descriptor,
    inventory,
)
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.defer import Defer
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.media_generate_handler import MediaGenerateHandler
from vibey.application.engine.services.media_handler import MediaHandler
from vibey.application.engine.services.media_plan_fanout import MediaPlanFanout
from vibey.application.engine.services.media_poll_handler import MediaPollHandler
from vibey.application.engine.services.media_provider_selector import MediaProviderSelector
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.media_asset_record import MediaAssetRecord
from vibey.domain.engine.models.media_asset_state import MediaAssetState
from vibey.domain.engine.models.media_job_state import MediaJobState
from vibey.domain.engine.models.media_manifest_entry import MediaManifestEntry
from vibey.domain.engine.models.media_modality import MediaModality
from vibey.domain.engine.models.moderation_verdict import ModerationVerdict
from vibey.domain.engine.models.phase import Phase

ASSET = "home.hero"


@dataclass
class World:
    project: UUID
    projects: FakeProjects
    assets: FakeAssets
    cursors: FakeCursors
    spend: FakeSpend
    budget: FakeBudget
    gates: FakeGates
    jobs: FakeJobRepository
    inventories: FakeInventories
    catalog: FakeCatalog
    prompts: FakePrompts

    def generate(self) -> MediaGenerateHandler:
        return MediaGenerateHandler(
            projects=self.projects,
            inventories=self.inventories,
            assets=self.assets,
            prompts=self.prompts,
            catalog=self.catalog,
            selector=MediaProviderSelector(cursors=self.cursors),
            spend=self.spend,
            budget=self.budget,
            gates=self.gates,
            jobs=self.jobs,
            clock=FakeClock(),
        )

    def poll(self) -> MediaPollHandler:
        return MediaPollHandler(
            projects=self.projects,
            assets=self.assets,
            catalog=self.catalog,
            jobs=self.jobs,
            clock=FakeClock(),
        )

    def job(self, kind: str = MediaHandler.GENERATE_KIND, **payload: object) -> JobRecord:
        body: dict[str, object] = {"asset_id": ASSET, "revision": 1}
        body.update(payload)
        return replace(make_job(self.project), kind=kind, phase=Phase.VISUAL_DESIGN, payload=body)


def world(
    *providers: FakeProvider, config: dict[str, object] | None = None, **budget: float
) -> World:
    project = uuid4()
    providers = providers or (FakeProvider(),)
    declared = {p.descriptor.provider_id: {"url": "http://127.0.0.1:1"} for p in providers}
    return World(
        project=project,
        projects=FakeProjects(project, {"media": {"providers": declared}, **(config or {})}),
        assets=FakeAssets(),
        cursors=FakeCursors(),
        spend=FakeSpend(),
        budget=FakeBudget(**budget),
        gates=FakeGates(),
        jobs=FakeJobRepository(),
        inventories=FakeInventories(inventory()),
        catalog=FakeCatalog(*providers),
        prompts=FakePrompts(),
    )


def _kinds(w: World) -> list[str]:
    return [j.kind for j in w.jobs._jobs.values()]


async def test_a_free_local_asset_is_selected_submitted_and_a_poll_is_queued() -> None:
    provider = FakeProvider()
    w = world(provider)
    outcome = await w.generate().handle(w.job())
    assert isinstance(outcome, Success)
    record = w.assets.records[(w.project, 1, ASSET, 1)]
    assert record.state is MediaAssetState.RUNNING and record.provider_id == "fake"
    assert record.operation_id.startswith("op-")
    assert not record.spend_recorded or w.spend.calls == 0
    assert _kinds(w) == [MediaHandler.POLL_KIND]
    queued = next(iter(w.jobs._jobs.values()))
    assert queued.run_after < datetime.now(UTC) + timedelta(
        seconds=29
    )  # not a long-running provider
    assert provider.generated[0][1]  # a provider-side idempotency key was sent


async def test_a_later_revision_is_generated_from_its_recorded_prompt_or_not_at_all() -> None:
    provider = FakeProvider()
    w = world(provider)
    missing = await w.generate().handle(w.job(revision=2))
    assert isinstance(missing, Failure) and missing.failure_class is FailureClass.WORK
    assert "no recorded prompt" in missing.detail and provider.generated == []
    w.prompts.texts[(w.project, 1, ASSET, 2)] = "a redder door"
    assert isinstance(await w.generate().handle(w.job(revision=2)), Success)
    assert provider.generated[0][0].prompt == "a redder door"


async def test_a_long_running_provider_polls_later_not_now() -> None:
    w = world(
        FakeProvider(descriptor("slow", long_running=True), submitted_state=MediaJobState.RUNNING)
    )
    await w.generate().handle(w.job())
    queued = next(iter(w.jobs._jobs.values()))
    assert queued.run_after >= NOW + timedelta(seconds=30)


async def test_replaying_the_job_never_submits_or_rotates_twice() -> None:
    provider = FakeProvider()
    w = world(provider)
    handler = w.generate()
    job = w.job()
    await handler.handle(job)
    await handler.handle(job)
    assert len(provider.generated) == 1
    assert w.cursors.saves == 1
    assert _kinds(w) == [MediaHandler.POLL_KIND]


async def test_a_replay_after_a_crash_mid_submission_resends_the_same_key() -> None:
    provider = FakeProvider()
    w = world(provider)
    first = await w.generate().handle(w.job())
    assert isinstance(first, Success)
    sent_key = provider.generated[0][1]
    key = (w.project, 1, ASSET, 1)
    w.assets.records[key] = replace(
        w.assets.records[key], state=MediaAssetState.SUBMITTING, operation_id=""
    )
    await w.generate().handle(w.job())
    assert [k for _, k in provider.generated] == [sent_key, sent_key]
    assert w.assets.records[key].state is MediaAssetState.RUNNING


async def test_a_finished_asset_is_a_noop() -> None:
    provider = FakeProvider()
    w = world(provider)
    key = (w.project, 1, ASSET, 1)
    w.assets.records[key] = MediaAssetRecord(ASSET, 1, "fake", "d", MediaAssetState.READY)
    outcome = await w.generate().handle(w.job())
    assert isinstance(outcome, Success) and outcome.result["state"] == "ready"
    assert provider.generated == []


async def test_paid_media_reserves_spend_once_before_submitting() -> None:
    paid = FakeProvider(
        descriptor("paid", external=True, declared_paid=True, cost_per_unit=0.4), estimate=0.4
    )
    w = world(
        paid,
        config={
            "media": {
                "allow_external": True,
                "providers": {
                    "paid": {
                        "url": "https://p.example.test",
                        "external": True,
                        "declared_paid": True,
                        "cost_per_unit": 0.4,
                    }
                },
            }
        },
        cap=5.0,
    )
    handler = w.generate()
    job = w.job()
    assert isinstance(await handler.handle(job), Success)
    assert isinstance(await handler.handle(job), Success)
    assert list(w.spend.entries.values()) == [0.4]
    assert len(paid.generated) == 1


async def test_paid_media_without_a_cap_parks_and_spends_nothing() -> None:
    paid = FakeProvider(descriptor("paid", declared_paid=True, cost_per_unit=1.0), estimate=1.0)
    w = world(paid)
    w.projects.config = {
        "media": {
            "providers": {
                "paid": {"url": "http://127.0.0.1:1", "declared_paid": True, "cost_per_unit": 1.0}
            }
        }
    }
    outcome = await w.generate().handle(w.job())
    assert isinstance(outcome, Park) and outcome.request.kind == MediaHandler.SPEND_GATE_KIND
    assert "no dollar cap" in outcome.request.prompt
    assert paid.generated == [] and w.spend.calls == 0
    # The choice is pinned, so answering does not rotate again.
    assert w.assets.records[(w.project, 1, ASSET, 1)].state is MediaAssetState.SELECTED


async def test_paid_media_over_the_cap_parks_and_a_grant_releases_it() -> None:
    paid = FakeProvider(descriptor("paid", declared_paid=True, cost_per_unit=1.0), estimate=1.0)
    w = world(paid, spent=4.5, cap=5.0)
    w.projects.config = {
        "media": {
            "providers": {
                "paid": {"url": "http://127.0.0.1:1", "declared_paid": True, "cost_per_unit": 1.0}
            }
        }
    }
    handler = w.generate()
    job = w.job()
    parked = await handler.handle(job)
    assert isinstance(parked, Park) and "$4.50 is spent of the $5.00 cap" in parked.request.prompt
    assert w.spend.calls == 0 and paid.generated == []
    w.gates.exists, w.gates.answer = True, {"max_dollars": 10}
    released = await handler.handle(job)
    assert isinstance(released, Success)
    assert w.spend.calls == 1 and len(paid.generated) == 1
    assert w.cursors.saves == 1  # the park and the release shared one selection


async def test_an_unanswered_gate_does_not_lift_the_cap() -> None:
    paid = FakeProvider(descriptor("paid", declared_paid=True, cost_per_unit=1.0), estimate=1.0)
    w = world(paid, spent=4.5, cap=5.0)
    w.projects.config = {
        "media": {
            "providers": {
                "paid": {"url": "http://127.0.0.1:1", "declared_paid": True, "cost_per_unit": 1.0}
            }
        }
    }
    w.gates.exists = True  # raised, not answered
    assert isinstance(await w.generate().handle(w.job()), Park)


async def test_a_gate_answer_that_grants_nothing_keeps_the_cap() -> None:
    paid = FakeProvider(descriptor("paid", declared_paid=True, cost_per_unit=1.0), estimate=1.0)
    w = world(paid, spent=4.5, cap=5.0)
    w.projects.config = {
        "media": {
            "providers": {
                "paid": {"url": "http://127.0.0.1:1", "declared_paid": True, "cost_per_unit": 1.0}
            }
        }
    }
    w.gates.exists, w.gates.answer = True, {"anything": "else"}
    assert isinstance(await w.generate().handle(w.job()), Park)


async def test_no_declared_provider_parks_for_a_person_not_a_worker() -> None:
    w = world(FakeProvider(descriptor("audio", modalities=frozenset({MediaModality.AUDIO}))))
    outcome = await w.generate().handle(w.job())
    assert isinstance(outcome, Park) and outcome.request.kind == MediaHandler.NO_PROVIDER_GATE_KIND
    assert "[media.providers]" in outcome.request.prompt


async def test_an_unreachable_provider_defers_without_failing() -> None:
    w = world(FakeProvider(available=False))
    outcome = await w.generate().handle(w.job())
    assert isinstance(outcome, Defer) and outcome.retry_at == NOW + timedelta(seconds=30)
    assert not outcome.capacity


async def test_estimate_errors_defer_or_fail_by_kind() -> None:
    w = world(FakeProvider(estimate_error=UNAVAILABLE("busy")))
    assert isinstance(await w.generate().handle(w.job()), Defer)
    w = world(FakeProvider(estimate_error=REFUSED("no")))
    failure = await w.generate().handle(w.job())
    assert isinstance(failure, Failure) and failure.failure_class is FailureClass.WORK


async def test_submission_errors_defer_or_fail_by_kind_and_a_retry_resumes() -> None:
    provider = FakeProvider(generate_error=UNAVAILABLE("busy"))
    w = world(provider)
    handler = w.generate()
    job = w.job()
    assert isinstance(await handler.handle(job), Defer)
    key = (w.project, 1, ASSET, 1)
    assert w.assets.records[key].state is MediaAssetState.SUBMITTING
    provider.generate_error = REFUSED("bad prompt")
    failure = await handler.handle(job)
    assert isinstance(failure, Failure) and "refused" in failure.detail
    provider.generate_error = None
    provider.submitted_state = MediaJobState.FAILED
    failed = await handler.handle(job)
    assert isinstance(failed, Failure) and "failed the submission" in failed.detail
    provider.submitted_state = MediaJobState.RUNNING
    assert isinstance(await handler.handle(job), Success)
    assert w.assets.records[key].state is MediaAssetState.RUNNING


async def test_the_handler_refuses_what_it_cannot_do() -> None:
    w = world()
    assert (
        await w.generate().handle(w.job(kind="visual.plan"))
    ).failure_class is FailureClass.VIBEY  # type: ignore[union-attr]
    bad = replace(w.job(), payload={"asset_id": 3})
    assert (await w.generate().handle(bad)).failure_class is FailureClass.VIBEY  # type: ignore[union-attr]
    w.projects.missing = True
    assert "unknown project" in (await w.generate().handle(w.job())).detail  # type: ignore[union-attr]
    w = world()
    w.projects.config = {"media": {"poll_seconds": 0}}
    assert "unusable [media]" in (await w.generate().handle(w.job())).detail  # type: ignore[union-attr]
    w = world()
    w.inventories.value = None
    assert "no media manifest entry" in (await w.generate().handle(w.job())).detail  # type: ignore[union-attr]
    w = world()
    assert "no media manifest entry" in (await w.generate().handle(w.job(asset_id="x.y"))).detail  # type: ignore[union-attr]


async def test_generation_can_be_turned_off() -> None:
    w = world(config={"media": {"generate": False}})
    outcome = await w.generate().handle(w.job())
    assert isinstance(outcome, Success) and "off" in str(outcome.result["skipped"])


async def test_a_provider_dropped_from_config_after_selection_fails_clearly() -> None:
    w = world(FakeProvider())
    await w.generate().handle(w.job())
    w.catalog = FakeCatalog()
    outcome = await w.generate().handle(w.job())
    assert isinstance(outcome, Failure) and "no longer declared" in outcome.detail


async def _running(provider: FakeProvider) -> World:
    w = world(provider)
    await w.generate().handle(w.job())
    return w


async def test_poll_downloads_moderates_and_stores_the_asset() -> None:
    w = await _running(FakeProvider())
    outcome = await w.poll().handle(w.job(MediaHandler.POLL_KIND))
    assert isinstance(outcome, Success) and outcome.result["state"] == "ready"
    record = w.assets.records[(w.project, 1, ASSET, 1)]
    assert record.state is MediaAssetState.READY
    assert record.artifact_path.endswith(".png") and record.artifact_digest
    assert record.moderation is not None and record.moderation.verdict is ModerationVerdict.ALLOWED
    again = await w.poll().handle(w.job(MediaHandler.POLL_KIND))
    assert isinstance(again, Success)  # replay is a no-op


async def test_poll_waits_while_the_provider_is_working() -> None:
    w = await _running(FakeProvider(poll_states=[MediaJobState.RUNNING, MediaJobState.PENDING]))
    for _ in range(2):
        assert isinstance(await w.poll().handle(w.job(MediaHandler.POLL_KIND)), Defer)
    assert isinstance(await w.poll().handle(w.job(MediaHandler.POLL_KIND)), Success)


async def test_a_blocked_asset_is_recorded_and_never_written() -> None:
    w = await _running(FakeProvider(verdict=ModerationVerdict.BLOCKED))
    outcome = await w.poll().handle(w.job(MediaHandler.POLL_KIND))
    assert isinstance(outcome, Success) and outcome.result["state"] == "blocked"
    assert w.assets.files == {}
    record = w.assets.records[(w.project, 1, ASSET, 1)]
    assert record.state is MediaAssetState.BLOCKED and record.artifact_path == ""
    again = await w.poll().handle(w.job(MediaHandler.POLL_KIND))  # a redelivery says the same thing
    assert isinstance(again, Success) and again.result == outcome.result
    bare = replace(record, moderation=None, detail="by hand")
    w.assets.records[(w.project, 1, ASSET, 1)] = bare
    settled = await w.poll().handle(w.job(MediaHandler.POLL_KIND))
    assert isinstance(settled, Success) and settled.result["reason"] == "by hand"


async def test_a_failed_operation_marks_the_record_and_fails_the_job() -> None:
    w = await _running(FakeProvider(poll_states=[MediaJobState.FAILED], poll_detail="oom"))
    outcome = await w.poll().handle(w.job(MediaHandler.POLL_KIND))
    assert isinstance(outcome, Failure) and "oom" in outcome.detail
    assert w.assets.records[(w.project, 1, ASSET, 1)].state is MediaAssetState.FAILED


async def test_poll_errors_defer_or_fail_by_kind() -> None:
    provider = FakeProvider(poll_error=UNAVAILABLE("down"))
    w = await _running(provider)
    assert isinstance(await w.poll().handle(w.job(MediaHandler.POLL_KIND)), Defer)
    provider.poll_error = REFUSED("gone")
    failure = await w.poll().handle(w.job(MediaHandler.POLL_KIND))
    assert isinstance(failure, Failure) and failure.failure_class is FailureClass.WORK


async def test_an_empty_file_is_a_failure_not_an_asset() -> None:
    w = await _running(FakeProvider(content=b""))
    outcome = await w.poll().handle(w.job(MediaHandler.POLL_KIND))
    assert isinstance(outcome, Failure) and "empty" in outcome.detail
    assert w.assets.files == {}


async def test_changed_bytes_for_an_existing_revision_are_our_bug_not_the_providers() -> None:
    w = await _running(FakeProvider())
    w.assets.write_error = FileExistsError("revision 1 of home.hero differs")
    outcome = await w.poll().handle(w.job(MediaHandler.POLL_KIND))
    assert isinstance(outcome, Failure) and outcome.failure_class is FailureClass.VIBEY


async def test_poll_refuses_what_it_cannot_do() -> None:
    w = world()
    assert (await w.poll().handle(w.job())).failure_class is FailureClass.VIBEY  # type: ignore[union-attr]
    assert (
        await w.poll().handle(replace(w.job(MediaHandler.POLL_KIND), payload={}))
    ).failure_class is FailureClass.VIBEY  # type: ignore[union-attr]
    w.projects.missing = True
    assert "unknown project" in (await w.poll().handle(w.job(MediaHandler.POLL_KIND))).detail  # type: ignore[union-attr]
    w = world()
    outcome = await w.poll().handle(w.job(MediaHandler.POLL_KIND))
    assert isinstance(outcome, Failure) and "no submitted operation" in outcome.detail
    w.assets.records[(w.project, 1, ASSET, 1)] = MediaAssetRecord(
        ASSET, 1, "gone", "d", MediaAssetState.RUNNING, operation_id="op"
    )
    gone = await w.poll().handle(w.job(MediaHandler.POLL_KIND))
    assert isinstance(gone, Failure) and "no longer declared" in gone.detail


async def test_fanout_enqueues_one_idempotent_job_per_manifest_entry() -> None:
    project = uuid4()
    jobs = FakeJobRepository()
    fanout = MediaPlanFanout(projects=FakeProjects(project), jobs=jobs)
    plan = inventory(
        MediaManifestEntry("hero", MediaModality.IMAGE, "a door"),
        MediaManifestEntry("chime", MediaModality.AUDIO, "a chime"),
    )
    assert await fanout.enqueue(project, 1, plan) == 2
    assert await fanout.enqueue(project, 1, plan) == 2
    queued = list(jobs._jobs.values())
    assert sorted(j.work_item_id or "" for j in queued) == ["home.chime", "home.hero"]
    assert {j.kind for j in queued} == {MediaHandler.PROMPT_KIND}
    assert queued[0].idempotency_key == MediaHandler.media_job_key(
        project, 1, MediaHandler.PROMPT_KIND, revision=1, asset_id=queued[0].work_item_id or ""
    )


async def test_fanout_does_nothing_when_off_or_the_project_is_unknown() -> None:
    project = uuid4()
    jobs = FakeJobRepository()
    off = FakeProjects(project, {"media": {"generate": False}})
    assert await MediaPlanFanout(projects=off, jobs=jobs).enqueue(project, 1, inventory()) == 0
    missing = FakeProjects(project)
    missing.missing = True
    assert await MediaPlanFanout(projects=missing, jobs=jobs).enqueue(project, 1, inventory()) == 0
    assert jobs._jobs == {}


@pytest.mark.parametrize("kind", [MediaHandler.GENERATE_KIND, MediaHandler.POLL_KIND])
def test_the_kinds_are_the_documented_ones(kind: str) -> None:
    assert kind.startswith("visual.media.")
