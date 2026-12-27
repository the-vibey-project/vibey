# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""``LedgerRestatement``: when an append only says again what the ledger says (vibey#1887)."""

from uuid import UUID

import pytest

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.services.ledger_restatement import LedgerRestatement

JOB = UUID(int=1)


@pytest.mark.parametrize(
    ("kind", "payload", "job_id", "causation_id"),
    [
        (EventKind.ARTIFACT_PRODUCED, {"artifact_id": "a"}, None, None),
        (EventKind.ARTIFACT_PRODUCED, {"artifact_id": "a"}, JOB, UUID(int=2)),
        (EventKind.ARTIFACT_PRODUCED, {"path": "a"}, JOB, None),
        (EventKind.ARTIFACT_PRODUCED, {"artifact_id": 3}, JOB, None),
        (EventKind.TURN_REQUESTED, {"artifact_id": "a"}, JOB, None),
    ],
)
def test_an_entry_that_must_always_be_appended_has_no_identity(
    kind: EventKind, payload: dict[str, object], job_id: UUID | None, causation_id: UUID | None
) -> None:
    identity = LedgerRestatement().identity(kind, payload, job_id=job_id, causation_id=causation_id)

    assert identity is None


def test_a_finding_is_the_same_thing_raised_or_resolved() -> None:
    identity = LedgerRestatement().identity(
        EventKind.FINDING_RESOLVED, {"finding_id": "f"}, job_id=JOB, causation_id=None
    )

    assert identity is not None
    assert (identity.field, identity.value) == ("finding_id", "f")
    assert identity.kinds == {EventKind.FINDING_RAISED, EventKind.FINDING_RESOLVED}
