# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The migrations' CHECK constraints and partial unique index, as Python predicates.

A CHECK passes when it is true *or unknown*, so each predicate answers `False` only when
SQL would. `tests/fakes/test_fake_db.py` holds this to `migrations/*.sql`: a new CHECK
fails there until it has a predicate or a reason in `NOT_MODELLED`.
"""

import re
from collections.abc import Callable, Mapping
from typing import Any

type Row = Mapping[str, Any]
type Predicate = Callable[[Row], bool]

_DIGEST = re.compile(r"[0-9a-f]{64}")


def _bounded(column: str) -> Predicate:
    return lambda row: len(row[column]) <= 2000


def _among(column: str, *allowed: str) -> Predicate:
    return lambda row: row[column] in allowed


CHECKS: Mapping[str, tuple[str, Predicate]] = {
    "project_cycle_bounded": ("project", lambda r: 1 <= r["cycle"] <= r["max_cycles"] + 1),
    "job_lease_consistent": (
        "job",
        lambda r: (
            (r["state"] == "leased")
            == (r["lease_owner"] is not None and r["lease_expires_at"] is not None)
        ),
    ),
    "no_self_dep": ("job_dependency", lambda r: r["job_id"] != r["depends_on_job_id"]),
    "job_bump_seq_positive": ("job", lambda r: r["bump_seq"] is None or r["bump_seq"] > 0),
    "job_bump_named_in_lane": (
        "job",
        lambda r: not r["bump_named"] or r["bump_seq"] is not None,
    ),
    "handoff_range_sane": ("handoff", lambda r: r["to_seq"] >= r["from_seq"]),
    "credits_never_have_a_deadline": (
        "engine_health",
        lambda r: r["capacity_state"] != "CreditsExhausted" or r["resets_at"] is None,
    ),
    "human_gate_request_id_with_answer": (
        "human_gate",
        lambda r: r["answer_request_id"] is None or r["answered_at"] is not None,
    ),
    "surface_operation_state": (
        "surface_operation",
        _among("state", "started", "done", "failed", "parked"),
    ),
    "surface_operation_attempts": ("surface_operation", lambda r: r["attempts"] >= 1),
    "surface_operation_detail_bounded": ("surface_operation", _bounded("detail")),
    "surface_dead_letter_reason": (
        "surface_dead_letter",
        _among(
            "reason",
            "malformed",
            "wrong_surface",
            "delivery_limit",
            "retries_exhausted",
            "failed",
            "expired",
            "outcome_unknown",
            "key_reused",
        ),
    ),
    "surface_dead_letter_detail_bounded": ("surface_dead_letter", _bounded("detail")),
    "surface_dead_letter_counts": (
        "surface_dead_letter",
        lambda r: r["attempts"] >= 0 and r["delivery_count"] >= 0,
    ),
    "surface_dead_letter_answer": (
        "surface_dead_letter",
        lambda r: (r["answered_at"] is None) == (r["answered_by"] is None),
    ),
    "job_outbox_status": ("job_outbox", _among("status", "pending", "sending", "sent", "failed")),
    "ledger_segment_range": (
        "ledger_segment",
        lambda r: r["first_seq"] >= 1 and r["last_seq"] >= r["first_seq"],
    ),
    "ledger_segment_codec": ("ledger_segment", lambda r: r["codec"] != ""),
    "ledger_segment_digest": (
        "ledger_segment",
        lambda r: _DIGEST.fullmatch(r["digest"]) is not None,
    ),
    "ledger_segment_manifest": (
        "ledger_segment",
        lambda r: (
            sum(
                r[c] is None
                for c in (
                    "plaintext_digest",
                    "plaintext_bytes",
                    "prev_link",
                    "end_link",
                    "chain_scheme",
                    "event_digests",
                )
            )
            in (0, 6)
        ),
    ),
    "forge_record_position": ("forge_record", lambda r: r["position"] >= 1),
    "forge_record_head": ("forge_record", lambda r: (r["position"] == 1) == (r["prev"] is None)),
    "forge_record_digests": (
        "forge_record",
        lambda r: all(_DIGEST.fullmatch(r[c]) is not None for c in ("sha256", "payload_sha256")),
    ),
    "forge_capture_position": ("forge_capture", lambda r: r["position"] >= 1),
}

_NO_MODEL = "triaged_ticket has no mapped model, so no statement can reach it in memory"

NOT_MODELLED: Mapping[str, str] = {
    "0020_triaged_ticket.sql:issue_number": _NO_MODEL,
    "0020_triaged_ticket.sql:priority_rank": _NO_MODEL,
    "triaged_ticket_bump_positive": _NO_MODEL,
    "triaged_ticket_lease_consistent": _NO_MODEL,
    "0022_state_sync.sql:base_commit": "state_sync has no mapped model",
    "0023_acp_session.sql:seq": "no in-memory test writes ACP session events yet",
    "0023_acp_session.sql:kind": "no in-memory test writes ACP session events yet",
}

#: The WHERE clause of each partial unique index the mapped models declare.
PARTIAL_INDEXES: Mapping[str, Predicate] = {
    "project_repo_live_uniq": lambda row: row["phase"] not in ("abandoned", "done"),
}
