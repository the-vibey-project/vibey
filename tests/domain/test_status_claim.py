# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The evidence-bounded status vocabulary (ADR-0040, sub-doctrine 10.f)."""

from datetime import UTC, datetime, timedelta

import pytest

from vibey.domain.engine.models.evidence_source import EvidenceSource
from vibey.domain.engine.models.evidence_status import EvidenceStatus
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.unrecognized_job_state import UnrecognizedJobState
from vibey.domain.engine.models.unrecognized_phase import UnrecognizedPhase
from vibey.domain.engine.services.interfaces.status_claim_interface import StatusClaimInterface
from vibey.domain.engine.services.interfaces.status_policy_interface import StatusPolicyInterface
from vibey.domain.engine.services.status_claim import StatusClaim
from vibey.domain.engine.services.status_policy import StatusPolicy

CUTOFF = datetime(2026, 10, 24, 12, 0, tzinfo=UTC)


def _claim(**overrides: object) -> StatusClaim:
    fields: dict[str, object] = {
        "subject": "project demo",
        "status": EvidenceStatus.ACTIVE,
        "source": EvidenceSource.STORE_SNAPSHOT,
        "locator": "job table",
        "scope": "project demo, build phase",
        "cutoff": CUTOFF,
    }
    fields.update(overrides)
    return StatusClaim(**fields)  # type: ignore[arg-type]


def test_the_vocabulary_is_adr_0040s() -> None:
    assert [s.value for s in EvidenceStatus] == [
        "unknown",
        "active",
        "blocked",
        "failed",
        "verified",
        "published",
    ]
    assert {s.name: s.value for s in EvidenceSource} == {
        "TRACKED_CODE": "tracked-code",
        "TEST_RESULT": "test-result",
        "REMOTE_RESPONSE": "remote-response",
        "EVENT_STREAM": "event-stream",
        "STORE_SNAPSHOT": "store-snapshot",
    }


@pytest.mark.parametrize(
    ("field", "message"),
    [
        ("subject", "subject must not be empty"),
        ("locator", "locator must not be empty"),
        ("scope", "scope must not be empty"),
    ],
)
def test_a_claim_refuses_blank_fields_and_a_naive_cutoff(field: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        _claim(**{field: "  "})
    with pytest.raises(ValueError, match="cutoff must be timezone-aware"):
        _claim(cutoff=datetime(2026, 10, 24, 12, 0))


def test_render_names_object_status_scope_source_and_cutoff() -> None:
    tail = (
        " — scope: project demo, build phase; source: store-snapshot (job table); "
        "cutoff: 2026-10-24T12:00:00+00:00"
    )
    assert _claim().render() == "project demo: active" + tail
    assert _claim(detail="ready 1, leased 0").render() == (
        "project demo: active (ready 1, leased 0)" + tail
    )


def test_to_payload_carries_every_field_as_text() -> None:
    payload = _claim(detail="ready 1, leased 0").to_payload()
    assert payload == {
        "subject": "project demo",
        "status": "active",
        "detail": "ready 1, leased 0",
        "source": "store-snapshot",
        "locator": "job table",
        "scope": "project demo, build phase",
        "cutoff": "2026-10-24T12:00:00+00:00",
    }
    assert all(isinstance(value, str) for value in payload.values())


@pytest.mark.parametrize(
    ("state", "expected"),
    [
        (JobState.READY, EvidenceStatus.ACTIVE),
        (JobState.LEASED, EvidenceStatus.ACTIVE),
        (JobState.AWAITING_HUMAN, EvidenceStatus.BLOCKED),
        (JobState.AWAITING_CAPACITY, EvidenceStatus.BLOCKED),
        (JobState.FAILED, EvidenceStatus.FAILED),
        (JobState.SUCCEEDED, None),
        (JobState.CANCELLED, None),
        (UnrecognizedJobState("paused"), EvidenceStatus.UNKNOWN),
    ],
)
def test_job_states_map_to_the_vocabulary(
    state: JobState | UnrecognizedJobState, expected: EvidenceStatus | None
) -> None:
    assert StatusClaim.status_policy().for_job_state(state) is expected


def test_every_job_state_is_mapped() -> None:
    assert set(StatusPolicy._JOB_STATES) == set(JobState)


_UNKNOWN_JOB = UnrecognizedJobState("paused")


@pytest.mark.parametrize(
    ("phase", "depth", "status", "detail"),
    [
        pytest.param(
            UnrecognizedPhase("hibernating"),
            {},
            EvidenceStatus.UNKNOWN,
            "phase hibernating is not one this vibey knows",
            id="rule-1-unrecognized-phase",
        ),
        pytest.param(
            Phase.ABANDONED,
            {JobState.READY: 3},
            EvidenceStatus.FAILED,
            "phase abandoned",
            id="rule-2-abandoned",
        ),
        pytest.param(
            Phase.DONE,
            {JobState.READY: 3},
            EvidenceStatus.UNKNOWN,
            "phase done is a marker; this surface reads no verification evidence",
            id="rule-3-done-is-a-marker",
        ),
        pytest.param(
            Phase.BUILD,
            {_UNKNOWN_JOB: 2, JobState.READY: 1},
            EvidenceStatus.UNKNOWN,
            "2 job(s) in a state this vibey does not know",
            id="rule-4-unknown-job-outranks-active",
        ),
        pytest.param(
            Phase.BUILD,
            {_UNKNOWN_JOB: 0, JobState.READY: 1},
            EvidenceStatus.ACTIVE,
            "ready 1, leased 0",
            id="rule-4-a-zero-count-is-not-evidence",
        ),
        pytest.param(
            Phase.BUILD,
            {JobState.READY: 1, JobState.LEASED: 2},
            EvidenceStatus.ACTIVE,
            "ready 1, leased 2",
            id="rule-5-active",
        ),
        pytest.param(
            Phase.BUILD,
            {JobState.AWAITING_HUMAN: 1, JobState.AWAITING_CAPACITY: 2},
            EvidenceStatus.BLOCKED,
            "awaiting_human 1, awaiting_capacity 2",
            id="rule-6-blocked",
        ),
        pytest.param(
            Phase.BUILD,
            {JobState.LEASED: 1, JobState.AWAITING_HUMAN: 1},
            EvidenceStatus.ACTIVE,
            "ready 0, leased 1",
            id="active-wins-over-blocked",
        ),
        pytest.param(
            Phase.BUILD,
            {JobState.SUCCEEDED: 4, JobState.FAILED: 1},
            EvidenceStatus.UNKNOWN,
            "no job is ready, leased or parked in phase build",
            id="rule-7-nothing-live",
        ),
    ],
)
def test_project_status_rules(
    phase: Phase | UnrecognizedPhase,
    depth: dict[JobState | UnrecognizedJobState, int],
    status: EvidenceStatus,
    detail: str,
) -> None:
    assert StatusClaim.status_policy().for_project(phase, depth) == (status, detail)


@pytest.mark.parametrize(
    ("statuses", "expected"),
    [
        ([], EvidenceStatus.UNKNOWN),
        ([EvidenceStatus.FAILED, EvidenceStatus.FAILED], EvidenceStatus.FAILED),
        ([EvidenceStatus.VERIFIED, EvidenceStatus.PUBLISHED], EvidenceStatus.VERIFIED),
        ([EvidenceStatus.PUBLISHED, EvidenceStatus.ACTIVE], EvidenceStatus.ACTIVE),
        ([EvidenceStatus.ACTIVE, EvidenceStatus.FAILED], EvidenceStatus.UNKNOWN),
        ([EvidenceStatus.UNKNOWN, EvidenceStatus.VERIFIED], EvidenceStatus.UNKNOWN),
        ([EvidenceStatus.BLOCKED, EvidenceStatus.ACTIVE], EvidenceStatus.UNKNOWN),
    ],
)
def test_narrowest_supported_status_wins(
    statuses: list[EvidenceStatus], expected: EvidenceStatus
) -> None:
    assert StatusClaim.status_policy().narrowest(statuses) is expected


def test_a_stale_claim_becomes_unknown() -> None:
    claim = _claim()
    ten = timedelta(minutes=10)
    stale = StatusClaim.status_policy().as_of(claim, CUTOFF + timedelta(minutes=11), ten)
    assert stale.status is EvidenceStatus.UNKNOWN
    assert stale.detail == ("stale: observed 0:11:00 before 2026-10-24T12:11:00+00:00")
    assert stale.subject == claim.subject
    assert StatusClaim.status_policy().as_of(claim, CUTOFF + timedelta(minutes=9), ten) is claim
    assert StatusClaim.status_policy().as_of(claim, CUTOFF + ten, ten) is claim


def test_as_of_refuses_a_naive_now_and_a_negative_age() -> None:
    with pytest.raises(ValueError, match="now must be timezone-aware"):
        StatusClaim.status_policy().as_of(
            _claim(), datetime(2026, 10, 24, 12, 5), timedelta(minutes=10)
        )
    with pytest.raises(ValueError, match="max_age must not be negative"):
        StatusClaim.status_policy().as_of(_claim(), CUTOFF, timedelta(seconds=-1))


def test_the_policy_and_a_claim_satisfy_their_interfaces() -> None:
    assert isinstance(StatusClaim.status_policy(), StatusPolicyInterface)
    assert isinstance(_claim(), StatusClaimInterface)
