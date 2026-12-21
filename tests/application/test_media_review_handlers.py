# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`visual.media.prompt` / `preview` / `review` / `regenerate` (plan sections 14.3-14.5), the
route back to DESIGN, the visual-ready guard's asset evidence and the review documents."""

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from uuid import UUID

from tests.application.fakes import FakeJobRepository, make_job
from tests.application.media_fakes import (
    NOW,
    FakeClock,
    FakeProjects,
    FakeReviews,
    asset_evidence,
    inventory,
)
from tests.application.test_media_handler import ASSET, World, world
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.models.design_event import DesignEvent
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.routed_back import RoutedBack
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.media_handler import MediaHandler
from vibey.application.engine.services.media_preview_handler import MediaPreviewHandler
from vibey.application.engine.services.media_prompt_handler import MediaPromptHandler
from vibey.application.engine.services.media_regenerate_handler import MediaRegenerateHandler
from vibey.application.engine.services.media_review_documents import MediaReviewDocuments
from vibey.application.engine.services.media_review_handler import MediaReviewHandler
from vibey.application.engine.services.media_review_state import MediaReviewState
from vibey.application.engine.services.visual_route_back import VisualRouteBack
from vibey.application.engine.services.visual_settings import VisualSettings
from vibey.domain.engine.models.asset_decision import AssetDecision
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.media_asset_record import MediaAssetRecord
from vibey.domain.engine.models.media_asset_state import MediaAssetState
from vibey.domain.engine.models.media_decision_record import MediaDecisionRecord
from vibey.domain.engine.models.media_manifest_entry import MediaManifestEntry
from vibey.domain.engine.models.media_modality import MediaModality
from vibey.domain.engine.models.moderation_result import ModerationResult
from vibey.domain.engine.models.moderation_verdict import ModerationVerdict
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.asset_status import AssetStatus

CHIME = "home.chime"


class Ledger:
    def __init__(self) -> None:
        self.events: list[DesignEvent] = []

    async def all_for_project(self, project_id: UUID) -> tuple[DesignEvent, ...]:
        return tuple(self.events)

    async def append(self, project_id, cycle, job_id, engine_id, event):  # type: ignore[no-untyped-def]
        self.events.append(event)


class Projects(FakeProjects):
    """`FakeProjects` whose phase and cycle a case can set, and that records transitions."""

    def __init__(self, project_id: UUID, config: Mapping[str, object] | None = None) -> None:
        super().__init__(project_id, config)
        self.phase = Phase.VISUAL_DESIGN
        self.cycle = 1
        self.transitions: list[dict[str, object]] = []

    async def get(self, project_id: UUID) -> ProjectRecord | None:
        found = await super().get(project_id)
        return None if found is None else replace(found, phase=self.phase, cycle=self.cycle)

    async def transition(self, project_id: UUID, **kwargs: object) -> None:
        self.transitions.append(kwargs)
        self.phase = kwargs["to"]  # type: ignore[assignment]
        self.cycle = kwargs.get("cycle") or self.cycle  # type: ignore[assignment]


@dataclass
class Rig:
    w: World
    reviews: FakeReviews = field(default_factory=FakeReviews)
    ledger: Ledger = field(default_factory=Ledger)

    @property
    def state(self) -> MediaReviewState:
        return MediaReviewState(assets=self.w.assets, reviews=self.reviews)

    @property
    def settings(self) -> VisualSettings:
        return VisualSettings(self.w.projects)

    def prompt(self) -> MediaPromptHandler:
        return MediaPromptHandler(
            settings=self.settings,
            inventories=self.w.inventories,
            prompts=self.w.prompts,
            reviews=self.reviews,
            jobs=self.w.jobs,
        )

    def preview(self) -> MediaPreviewHandler:
        return MediaPreviewHandler(
            settings=self.settings,
            inventories=self.w.inventories,
            assets=self.w.assets,
            reviews=self.reviews,
            state=self.state,
            jobs=self.w.jobs,
        )

    def route_back(self) -> VisualRouteBack:
        projects = self.w.projects
        return VisualRouteBack(
            projects=projects,
            transitions=projects,  # type: ignore[arg-type]
            ledger=self.ledger,
            jobs=self.w.jobs,
            clock=FakeClock(),
        )

    def review(self) -> MediaReviewHandler:
        return MediaReviewHandler(
            settings=self.settings,
            inventories=self.w.inventories,
            reviews=self.reviews,
            state=self.state,
            gates=self.w.gates,  # type: ignore[arg-type]
            jobs=self.w.jobs,
            route_back=self.route_back(),
            ledger=self.ledger,
            clock=FakeClock(),
        )

    def regenerate(self) -> MediaRegenerateHandler:
        return MediaRegenerateHandler(
            settings=self.settings,
            assets=self.w.assets,
            reviews=self.reviews,
            jobs=self.w.jobs,
        )

    def job(self, kind: str, **payload: object) -> JobRecord:
        return self.w.job(kind, **payload)

    def review_job(self, **revisions: int) -> JobRecord:
        pinned = revisions or {ASSET: 1, CHIME: 1}
        return replace(
            make_job(self.w.project),
            kind=MediaHandler.REVIEW_KIND,
            phase=Phase.VISUAL_DESIGN,
            payload={"revisions": pinned},
        )

    def kinds(self) -> list[str]:
        return sorted(j.kind for j in self.w.jobs._jobs.values())

    def answer(self, answer: Mapping[str, object]) -> None:
        self.w.gates.exists = True
        self.w.gates.answer = answer


def rig(*, config: dict[str, object] | None = None, assets: bool = True) -> Rig:
    w = world(config=config)
    w = replace(
        w,
        projects=Projects(w.project, w.projects.config),
        inventories=type(w.inventories)(
            inventory(
                MediaManifestEntry("hero", MediaModality.IMAGE, "a red door"),
                MediaManifestEntry("chime", MediaModality.AUDIO, "a soft chime"),
            )
        ),
        jobs=FakeJobRepository(),
    )
    result = Rig(w)
    if assets:
        for asset_id in (ASSET, CHIME):
            settle(result, asset_id, 1)
    return result


def settle(
    r: Rig, asset_id: str, revision: int, state: MediaAssetState = MediaAssetState.READY
) -> MediaAssetRecord:
    record = MediaAssetRecord(
        asset_id,
        revision,
        "fake",
        "d" * 64,
        state,
        artifact_path=f".vibey/context/visual/assets/{asset_id}/{revision}/x.png",
        artifact_digest="e" * 64,
    )
    r.w.assets.records[(r.w.project, 1, asset_id, revision)] = record
    return record


def decide(
    r: Rig, asset_id: str, revision: int, decision: AssetDecision, feedback: str = ""
) -> None:
    r.reviews.decisions[(r.w.project, 1, asset_id, revision)] = MediaDecisionRecord(
        asset_id, revision, decision, feedback
    )


# --- visual.media.prompt ------------------------------------------------------------------


async def test_the_first_prompt_is_the_manifests_own_and_queues_generation() -> None:
    r = rig(assets=False)
    outcome = await r.prompt().handle(r.job(MediaHandler.PROMPT_KIND))
    assert isinstance(outcome, Success)
    assert r.w.prompts.texts[(r.w.project, 1, ASSET, 1)] == "a red door"
    assert r.kinds() == [MediaHandler.GENERATE_KIND]


async def test_a_regenerated_prompt_carries_the_feedback_on_earlier_revisions() -> None:
    r = rig(assets=False)
    decide(r, ASSET, 1, AssetDecision.REGENERATE, "make it redder")
    decide(r, ASSET, 2, AssetDecision.ACCEPTED)
    outcome = await r.prompt().handle(r.job(MediaHandler.PROMPT_KIND, revision=3))
    assert isinstance(outcome, Success)
    saved = r.w.prompts.texts[(r.w.project, 1, ASSET, 3)]
    assert saved.startswith("a red door") and "make it redder" in saved


async def test_a_prompt_job_refuses_what_it_cannot_do() -> None:
    r = rig(assets=False)
    wrong = await r.prompt().handle(r.job(MediaHandler.GENERATE_KIND))
    assert isinstance(wrong, Failure) and wrong.failure_class is FailureClass.VIBEY
    bad = await r.prompt().handle(r.job(MediaHandler.PROMPT_KIND, asset_id=7))
    assert isinstance(bad, Failure) and wrong.failure_class is FailureClass.VIBEY
    unknown = await r.prompt().handle(r.job(MediaHandler.PROMPT_KIND, asset_id="home.nothing"))
    assert isinstance(unknown, Failure) and unknown.failure_class is FailureClass.WORK
    r.w.inventories.value = None
    assert isinstance(await r.prompt().handle(r.job(MediaHandler.PROMPT_KIND)), Failure)
    r.w.projects.missing = True
    assert isinstance(await r.prompt().handle(r.job(MediaHandler.PROMPT_KIND)), Failure)


async def test_a_prompt_job_is_a_noop_when_generation_is_off() -> None:
    r = rig(config={"media": {"generate": False}}, assets=False)
    outcome = await r.prompt().handle(r.job(MediaHandler.PROMPT_KIND))
    assert isinstance(outcome, Success) and r.w.jobs._jobs == {}


async def test_a_different_prompt_for_a_saved_revision_is_our_bug() -> None:
    r = rig(assets=False)
    r.w.prompts.texts[(r.w.project, 1, ASSET, 1)] = "something else"
    outcome = await r.prompt().handle(r.job(MediaHandler.PROMPT_KIND))
    assert isinstance(outcome, Failure) and outcome.failure_class is FailureClass.VIBEY


async def test_bad_visual_config_fails_the_job_by_name() -> None:
    r = rig(config={"visual": {"surprise": 1}}, assets=False)
    outcome = await r.prompt().handle(r.job(MediaHandler.PROMPT_KIND))
    assert isinstance(outcome, Failure) and "visual.surprise" in outcome.detail


# --- visual.media.preview -----------------------------------------------------------------


async def test_the_last_asset_to_settle_queues_the_review_pinned_to_its_revisions() -> None:
    r = rig()
    outcome = await r.preview().handle(r.job(MediaHandler.PREVIEW_KIND))
    assert isinstance(outcome, Success) and outcome.result["review"] == "queued"
    assert "index" in r.reviews.previews and "home.hero" in r.reviews.previews
    (queued,) = r.w.jobs._jobs.values()
    assert queued.kind == MediaHandler.REVIEW_KIND and queued.payload == {
        "revisions": {ASSET: 1, CHIME: 1}
    }
    again = await r.preview().handle(r.job(MediaHandler.PREVIEW_KIND))
    assert isinstance(again, Success) and len(r.w.jobs._jobs) == 1


async def test_a_preview_waits_while_a_neighbour_is_still_being_made() -> None:
    r = rig()
    settle(r, CHIME, 1, MediaAssetState.RUNNING)
    outcome = await r.preview().handle(r.job(MediaHandler.PREVIEW_KIND))
    assert isinstance(outcome, Success) and outcome.result["review"] == "waiting"
    assert r.w.jobs._jobs == {} and "index" not in r.reviews.previews


async def test_a_preview_job_refuses_what_it_cannot_do() -> None:
    r = rig()
    assert isinstance(await r.preview().handle(r.job(MediaHandler.PROMPT_KIND)), Failure)
    assert isinstance(
        await r.preview().handle(r.job(MediaHandler.PREVIEW_KIND, revision=0)), Failure
    )
    nothing = await r.preview().handle(r.job(MediaHandler.PREVIEW_KIND, revision=9))
    assert isinstance(nothing, Failure) and nothing.failure_class is FailureClass.WORK
    r.w.inventories.value = None
    assert isinstance(await r.preview().handle(r.job(MediaHandler.PREVIEW_KIND)), Failure)
    r.w.projects.missing = True
    assert isinstance(await r.preview().handle(r.job(MediaHandler.PREVIEW_KIND)), Failure)


async def test_a_preview_is_a_noop_when_generation_is_off() -> None:
    r = rig(config={"media": {"generate": False}})
    assert isinstance(await r.preview().handle(r.job(MediaHandler.PREVIEW_KIND)), Success)
    assert r.reviews.previews == {}


# --- visual.media.review ------------------------------------------------------------------


async def test_the_first_delivery_parks_on_one_gate_listing_every_asset() -> None:
    r = rig()
    outcome = await r.review().handle(r.review_job())
    assert isinstance(outcome, Park) and outcome.request.kind == MediaReviewHandler.REVIEW_GATE_KIND
    assert ASSET in outcome.request.prompt and CHIME in outcome.request.prompt
    assert "at most 3 per asset" in outcome.request.prompt


async def test_accepting_everything_records_decisions_and_finishes() -> None:
    r = rig()
    r.answer({"accept_all": True})
    outcome = await r.review().handle(r.review_job())
    assert isinstance(outcome, Success) and outcome.result == {"decided": 2}
    assert r.reviews.decisions[(r.w.project, 1, ASSET, 1)].decision is AssetDecision.ACCEPTED
    assert [e.kind for e in r.ledger.events] == [EventKind.VISUAL_ASSET_DECIDED] * 2
    assert r.reviews.review is not None and "accepted" in r.reviews.review
    again = await r.review().handle(r.review_job())
    assert isinstance(again, Success) and len(r.ledger.events) == 2


async def test_a_regenerate_decision_queues_the_next_revision_and_finishes_the_round() -> None:
    r = rig()
    r.answer(
        {
            "assets": {
                ASSET: {"decision": "regenerate", "feedback": "redder"},
                CHIME: "accept",
            }
        }
    )
    outcome = await r.review().handle(r.review_job())
    assert isinstance(outcome, Success)
    assert r.kinds() == [MediaHandler.REGENERATE_KIND]
    queued = next(iter(r.w.jobs._jobs.values()))
    assert queued.payload == {"asset_id": ASSET, "revision": 1}
    assert r.reviews.decisions[(r.w.project, 1, ASSET, 1)].feedback == "redder"


async def test_an_asset_the_answer_leaves_out_is_asked_about_again() -> None:
    r = rig()
    r.answer({"assets": {ASSET: "accept"}})
    outcome = await r.review().handle(r.review_job())
    assert isinstance(outcome, Park)
    assert CHIME in outcome.request.prompt and f"- {ASSET} (" not in outcome.request.prompt


async def test_an_unreadable_answer_parks_again_saying_what_was_wrong() -> None:
    r = rig()
    r.answer({"assets": {"nope": "accept"}})
    outcome = await r.review().handle(r.review_job())
    assert isinstance(outcome, Park) and "'nope' is not an asset" in outcome.request.prompt
    assert r.reviews.decisions == {}


async def test_regeneration_past_the_limit_is_refused_and_asked_again() -> None:
    r = rig(config={"visual": {"max_regenerations": 1}})
    settle(r, ASSET, 2)
    r.answer({"assets": {ASSET: {"decision": "regenerate", "feedback": "again"}}})
    outcome = await r.review().handle(r.review_job(**{ASSET: 2, CHIME: 1}))
    assert isinstance(outcome, Park) and "limit is 1" in outcome.request.prompt
    assert r.w.jobs._jobs == {}


async def test_regeneration_turned_off_says_so_on_the_gate() -> None:
    r = rig(config={"visual": {"max_regenerations": 0}})
    outcome = await r.review().handle(r.review_job())
    assert isinstance(outcome, Park) and "regeneration is off" in outcome.request.prompt


async def test_a_decision_that_contradicts_a_stored_one_is_asked_again() -> None:
    r = rig()
    decide(r, ASSET, 1, AssetDecision.ACCEPTED)
    r.reviews.decisions.pop((r.w.project, 1, ASSET, 1))
    original = r.reviews.save_decision

    async def refuse(project_id: UUID, cycle: int, decision: MediaDecisionRecord) -> bool:
        raise ValueError(f"{decision.asset_id} r1 is already decided")

    r.reviews.save_decision = refuse  # type: ignore[method-assign]
    r.answer({"assets": {ASSET: "accept"}})
    outcome = await r.review().handle(r.review_job())
    assert isinstance(outcome, Park) and "already decided" in outcome.request.prompt
    r.reviews.save_decision = original  # type: ignore[method-assign]


async def test_rejecting_the_direction_routes_back_to_design() -> None:
    r = rig()
    r.answer({"direction": "reject", "feedback": "wrong brand"})
    outcome = await r.review().handle(r.review_job())
    assert isinstance(outcome, Success) and outcome.result["routed_to"] == "design"
    assert r.w.projects.phase is Phase.DESIGN and r.w.projects.cycle == 2  # type: ignore[attr-defined]
    assert r.reviews.decisions == {}
    rejected = [e for e in r.ledger.events if e.kind is EventKind.VISUAL_DIRECTION_REJECTED]
    assert rejected[0].payload == {"cycle": 1, "feedback": "wrong brand"}
    assert r.kinds() == ["design.interview"]


async def test_a_route_that_cannot_be_taken_ends_the_review_with_its_failure() -> None:
    r = rig()
    r.w.projects.phase = Phase.DONE  # type: ignore[attr-defined]
    r.answer({"direction": "reject"})
    outcome = await r.review().handle(r.review_job())
    assert isinstance(outcome, Failure) and outcome.failure_class is FailureClass.WORK


async def test_a_review_job_refuses_what_it_cannot_do() -> None:
    r = rig()
    assert isinstance(await r.review().handle(r.job(MediaHandler.PROMPT_KIND)), Failure)
    for payload in ({}, {"revisions": {}}, {"revisions": {"a": 0}}, {"revisions": {1: 1}}):
        bad = replace(r.review_job(), payload=payload)
        outcome = await r.review().handle(bad)
        assert isinstance(outcome, Failure) and outcome.failure_class is FailureClass.VIBEY
    settle(r, CHIME, 1, MediaAssetState.RUNNING)
    unsettled = await r.review().handle(r.review_job())
    assert isinstance(unsettled, Failure) and unsettled.failure_class is FailureClass.WORK
    r.w.projects.missing = True
    assert isinstance(await r.review().handle(r.review_job()), Failure)


async def test_a_review_is_a_noop_when_generation_is_off() -> None:
    r = rig(config={"media": {"generate": False}})
    assert isinstance(await r.review().handle(r.review_job()), Success)


async def test_the_review_state_reads_pinned_and_newest_revisions() -> None:
    r = rig()
    settle(r, ASSET, 2)
    decide(r, ASSET, 1, AssetDecision.REGENERATE, "x")
    newest = await r.state.newest(r.w.project, 1, (ASSET, CHIME, "home.none"))
    assert [s.revision for s in newest] == [2, 1, 0]
    assert newest[0].decision is None
    pinned = await r.state.pinned(r.w.project, 1, {ASSET: 1})
    assert pinned[0].decision is not None and pinned[0].decision.feedback == "x"


# --- visual.media.regenerate --------------------------------------------------------------


async def test_a_regeneration_queues_the_next_revisions_prompt() -> None:
    r = rig()
    decide(r, ASSET, 1, AssetDecision.REGENERATE, "redder")
    outcome = await r.regenerate().handle(r.job(MediaHandler.REGENERATE_KIND))
    assert isinstance(outcome, Success) and outcome.result["revision"] == 2
    queued = next(iter(r.w.jobs._jobs.values()))
    assert queued.kind == MediaHandler.PROMPT_KIND and queued.payload == {
        "asset_id": ASSET,
        "revision": 2,
    }
    assert (r.w.project, 1, ASSET, 1) in r.w.assets.records


async def test_a_regeneration_job_refuses_what_it_cannot_do() -> None:
    r = rig()
    assert isinstance(await r.regenerate().handle(r.job(MediaHandler.PROMPT_KIND)), Failure)
    assert isinstance(
        await r.regenerate().handle(r.job(MediaHandler.REGENERATE_KIND, revision=0)), Failure
    )
    none_asked = await r.regenerate().handle(r.job(MediaHandler.REGENERATE_KIND))
    assert isinstance(none_asked, Failure) and "no regeneration was requested" in none_asked.detail
    decide(r, ASSET, 1, AssetDecision.ACCEPTED)
    assert isinstance(await r.regenerate().handle(r.job(MediaHandler.REGENERATE_KIND)), Failure)
    decide(r, ASSET, 1, AssetDecision.REGENERATE, "x")
    r.w.assets.records.clear()
    norecord = await r.regenerate().handle(r.job(MediaHandler.REGENERATE_KIND))
    assert isinstance(norecord, Failure) and "has no record" in norecord.detail
    r.w.projects.missing = True
    assert isinstance(await r.regenerate().handle(r.job(MediaHandler.REGENERATE_KIND)), Failure)


async def test_a_regeneration_past_the_bound_fails_without_queueing() -> None:
    r = rig(config={"visual": {"max_regenerations": 0}})
    decide(r, ASSET, 1, AssetDecision.REGENERATE, "x")
    outcome = await r.regenerate().handle(r.job(MediaHandler.REGENERATE_KIND))
    assert isinstance(outcome, Failure) and "limit of 0" in outcome.detail
    assert r.w.jobs._jobs == {}


# --- the route back to DESIGN -------------------------------------------------------------


async def test_the_route_back_is_replay_safe() -> None:
    r = rig()
    job = r.review_job()
    first = await r.route_back().route(job, feedback="no")
    assert first == RoutedBack(2, already=False)
    assert r.w.projects.transitions[0]["guard"] == VisualRouteBack.ROUTE_GUARD  # type: ignore[attr-defined]
    second = await r.route_back().route(job, feedback="no")
    assert second == RoutedBack(2, already=True)
    assert len(r.w.projects.transitions) == 1  # type: ignore[attr-defined]
    assert len(r.ledger.events) == 1 and r.kinds() == ["design.interview"]


async def test_a_crash_after_the_ledger_write_does_not_write_it_twice() -> None:
    r = rig()
    job = r.review_job()
    await r.route_back()._record_rejection(job, "no")
    routed = await r.route_back().route(job, feedback="no")
    assert routed == RoutedBack(2, already=False) and len(r.ledger.events) == 1


async def test_the_route_back_for_an_unknown_project_fails() -> None:
    r = rig()
    r.w.projects.missing = True
    outcome = await r.route_back().route(r.review_job(), feedback="")
    assert isinstance(outcome, Failure)


# --- the guard's asset evidence -----------------------------------------------------------


async def test_the_guard_lists_assets_that_are_not_accepted_or_waived() -> None:
    r = rig()
    decide(r, ASSET, 1, AssetDecision.ACCEPTED)
    evidence = asset_evidence(r.w.assets, r.reviews)
    project = await r.w.projects.get(r.w.project)
    assert project is not None
    plan = r.w.inventories.value
    assert plan is not None
    blocking = await evidence.unresolved(project, plan)
    assert blocking == (f"{CHIME}: revision 1 awaits a decision",)
    decide(r, CHIME, 1, AssetDecision.WAIVED)
    assert await evidence.unresolved(project, plan) == ()


async def test_the_guard_expects_nothing_when_generation_or_the_check_is_off() -> None:
    plan = inventory()
    for config in ({"media": {"generate": False}}, {"visual": {"require_assets_accepted": False}}):
        r = rig(config=config, assets=False)
        project = await r.w.projects.get(r.w.project)
        assert project is not None
        assert await asset_evidence(r.w.assets, r.reviews).unresolved(project, plan) == ()
    unsettled = rig(assets=False)
    project = await unsettled.w.projects.get(unsettled.w.project)
    assert project is not None
    assert await asset_evidence(unsettled.w.assets, unsettled.reviews).unresolved(project, plan)


# --- the review documents -----------------------------------------------------------------


def test_the_documents_state_only_what_the_records_hold() -> None:
    docs = MediaReviewDocuments()
    entry = MediaManifestEntry("hero", MediaModality.IMAGE, "a red door")
    ready = MediaAssetRecord(
        ASSET,
        2,
        "fake",
        "d" * 64,
        MediaAssetState.READY,
        artifact_path="a/b.png",
        artifact_digest="e" * 64,
        moderation=ModerationResult(ModerationVerdict.ALLOWED),
    )
    text = docs.asset_preview(entry, ready)
    assert "revision 2" in text and "a/b.png" in text and "Moderation: allowed" in text
    blocked = replace(
        ready,
        state=MediaAssetState.BLOCKED,
        moderation=ModerationResult(ModerationVerdict.BLOCKED, "nope"),
    )
    assert "(nope)" in docs.asset_preview(entry, blocked)
    failed = MediaAssetRecord(ASSET, 1, "fake", "d" * 64, MediaAssetState.FAILED, detail="boom")
    assert "Failure: boom" in docs.asset_preview(entry, failed)

    manifest = {ASSET: entry, CHIME: MediaManifestEntry("chime", MediaModality.AUDIO, "x")}
    statuses = (
        AssetStatus(ASSET, ready, MediaDecisionRecord(ASSET, 2, AssetDecision.REGENERATE, "more")),
        AssetStatus(CHIME, None, None),
    )
    assert "revision 2" in docs.gallery(statuses, manifest)
    decisions = docs.decisions(statuses)
    assert "regenerate - more" in decisions and "undecided" in decisions
    plain = AssetStatus(ASSET, ready, MediaDecisionRecord(ASSET, 2, AssetDecision.ACCEPTED))
    assert docs.decisions((plain,)).rstrip().endswith("accepted")


def test_the_fakes_agree_with_the_clock() -> None:
    assert FakeClock().now() == NOW
