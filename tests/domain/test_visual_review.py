# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The visual stage's review values (plan section 14.4): decisions, answers and prompts."""

import pytest

from vibey.domain.engine.models.asset_decision import AssetDecision
from vibey.domain.engine.models.media_asset_record import MediaAssetRecord
from vibey.domain.engine.models.media_asset_state import MediaAssetState
from vibey.domain.engine.models.media_decision_record import MediaDecisionRecord
from vibey.domain.engine.models.review_answer_error import ReviewAnswerError
from vibey.domain.engine.services.asset_status import AssetStatus
from vibey.domain.engine.services.visual_review import VisualReview

IDS = ("home.hero", "home.chime")


def _record(state: MediaAssetState, revision: int = 1, **fields: object) -> MediaAssetRecord:
    return MediaAssetRecord("home.hero", revision, "fake", "d" * 64, state, **fields)  # type: ignore[arg-type]


def _decision(kind: AssetDecision, revision: int = 1) -> MediaDecisionRecord:
    return MediaDecisionRecord("home.hero", revision, kind, "more red")


def test_a_decision_round_trips_through_its_stored_form() -> None:
    decision = _decision(AssetDecision.REGENERATE, 2)
    assert MediaDecisionRecord.from_data(decision.to_data()) == decision


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"asset_id": "a", "revision": "1", "decision": "accepted"},
        {"asset_id": "a", "revision": 1, "decision": "maybe"},
        {"asset_id": "a", "revision": None, "decision": "accepted"},
    ],
)
def test_a_malformed_stored_decision_is_refused_not_guessed(data: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        MediaDecisionRecord.from_data(data)


def test_a_status_without_a_record_is_not_generated() -> None:
    status = AssetStatus("home.hero", None, None)
    assert (status.revision, status.location, status.settled) == (0, "not generated", False)
    assert not status.resolved and not status.undecided
    assert status.reason() == "home.hero: not generated"


def test_a_status_says_where_the_file_is_or_why_there_is_none() -> None:
    ready = AssetStatus("home.hero", _record(MediaAssetState.READY, artifact_path="a/b.png"), None)
    assert ready.location == "a/b.png" and ready.settled and ready.undecided
    blocked = AssetStatus(
        "home.hero", _record(MediaAssetState.BLOCKED, detail="moderation said no"), None
    )
    assert blocked.location == "blocked: moderation said no"
    bare = AssetStatus("home.hero", _record(MediaAssetState.FAILED), None)
    assert bare.location == "failed: no file"


def test_the_reason_an_asset_still_blocks_names_its_stage() -> None:
    running = AssetStatus("home.hero", _record(MediaAssetState.RUNNING), None)
    assert "still being generated (running)" in running.reason()
    waiting = AssetStatus("home.hero", _record(MediaAssetState.READY), None)
    assert waiting.reason() == "home.hero: revision 1 awaits a decision"
    sent = AssetStatus(
        "home.hero", _record(MediaAssetState.READY), _decision(AssetDecision.REGENERATE)
    )
    assert sent.reason() == "home.hero: revision 1 was sent for regeneration"


def test_only_accepted_or_waived_resolves_an_asset() -> None:
    ready = _record(MediaAssetState.READY)
    accepted = AssetStatus("home.hero", ready, _decision(AssetDecision.ACCEPTED))
    waived = AssetStatus("home.hero", ready, _decision(AssetDecision.WAIVED))
    regenerate = AssetStatus("home.hero", ready, _decision(AssetDecision.REGENERATE))
    assert accepted.resolved and waived.resolved and not regenerate.resolved
    assert VisualReview.unresolved([accepted, waived]) == ()
    assert len(VisualReview.unresolved([accepted, regenerate])) == 1


def test_an_accepted_old_revision_does_not_cover_a_new_one() -> None:
    newer = AssetStatus("home.hero", _record(MediaAssetState.READY, 2), None)
    assert not newer.resolved


def test_an_answer_can_decide_assets_by_word_or_by_object() -> None:
    parsed = VisualReview.parse_review_answer(
        {
            "assets": {
                "home.hero": {"decision": "Regenerate", "feedback": "  more red  "},
                "home.chime": "waive",
            }
        },
        IDS,
        max_feedback_chars=50,
    )
    assert not isinstance(parsed, ReviewAnswerError)
    assert parsed.intents["home.hero"].decision is AssetDecision.REGENERATE
    assert parsed.intents["home.hero"].feedback == "more red"
    assert parsed.intents["home.chime"].decision is AssetDecision.WAIVED
    assert not parsed.reject_direction


def test_accept_all_accepts_every_asset_and_a_named_one_overrides_it() -> None:
    parsed = VisualReview.parse_review_answer(
        {"accept_all": True, "assets": {"home.chime": "waive"}}, IDS, max_feedback_chars=50
    )
    assert not isinstance(parsed, ReviewAnswerError)
    assert parsed.intents["home.hero"].decision is AssetDecision.ACCEPTED
    assert parsed.intents["home.chime"].decision is AssetDecision.WAIVED


def test_an_answer_may_arrive_nested_under_answers() -> None:
    parsed = VisualReview.parse_review_answer(
        {"answers": {"assets": {"home.hero": "accept"}}}, IDS, max_feedback_chars=50
    )
    assert not isinstance(parsed, ReviewAnswerError)
    assert list(parsed.intents) == ["home.hero"]


def test_rejecting_the_direction_carries_bounded_feedback() -> None:
    parsed = VisualReview.parse_review_answer(
        {"direction": "REJECT", "feedback": "x" * 99}, IDS, max_feedback_chars=10
    )
    assert not isinstance(parsed, ReviewAnswerError)
    assert parsed.reject_direction and parsed.direction_feedback == "x" * 10


@pytest.mark.parametrize(
    "answer",
    [
        {"assets": []},
        {"assets": {"nope": "accept"}},
        {"assets": {"home.hero": 3}},
        {"assets": {"home.hero": "love"}},
        {"assets": {"home.hero": "regenerate"}},
        {"direction": "bless"},
    ],
)
def test_an_answer_with_anything_unknown_is_refused_whole(answer: dict[str, object]) -> None:
    assert isinstance(
        VisualReview.parse_review_answer(answer, IDS, max_feedback_chars=50), ReviewAnswerError
    )


def test_an_empty_answer_decides_nothing() -> None:
    parsed = VisualReview.parse_review_answer({}, IDS, max_feedback_chars=50)
    assert not isinstance(parsed, ReviewAnswerError)
    assert parsed.intents == {} and not parsed.reject_direction


def test_a_prompt_with_no_feedback_is_the_manifests_own() -> None:
    assert VisualReview.revised_prompt("a red door", [], max_chars=100) == "a red door"


def test_feedback_is_appended_in_order_and_bounded_to_the_newest() -> None:
    both = VisualReview.revised_prompt("a door", ["first", "second"], max_chars=100)
    assert both.index("first") < both.index("second") and both.startswith("a door")
    bounded = VisualReview.revised_prompt("a door", ["first note", "second note"], max_chars=12)
    assert "second note" in bounded and "first note" not in bounded
    clipped = VisualReview.revised_prompt("a door", ["y" * 50], max_chars=5)
    assert "yyyyy" in clipped and "yyyyyy" not in clipped
