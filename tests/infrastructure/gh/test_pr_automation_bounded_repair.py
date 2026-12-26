# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The paper's bounded-repair theorem, checked over every outcome a lineage can meet.

Absent contributor pushes, a lineage performs at most `A * (1 + k_max)` repairs, and every
repair or refill strictly decreases `(k_max - k, A - a)` (docs/paper.md, Bounded repair).
The search walks each reachable state of `PrAutomation` under every review verdict, check
result, conflict, unfixable answer and refill.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.infrastructure.gh.forge_doubles import RecordingForge
from tests.infrastructure.gh.test_pr_automation import check, pr
from vibey.infrastructure.gh.models.automation_state import AutomationState
from vibey.infrastructure.gh.models.branch_sync_config import BranchSyncConfig
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.models.pr_automation_config import PrAutomationConfig
from vibey.infrastructure.gh.services.pr_automation import PrAutomation

GREEN = {"statusCheckRollup": [check()]}
RED = {"statusCheckRollup": [check(conclusion="FAILURE")]}
CONFLICT = {"mergeable": "CONFLICTING", "statusCheckRollup": [check()]}


def _request(head: str, state: AutomationState, **changes: object) -> dict[str, object]:
    body = PrAutomation.state_body(state, "x")
    return pr(headRefOid=head, comments=[{"body": body}], **changes)


@pytest.mark.parametrize("attempts", [1, 2, 3])
@pytest.mark.parametrize("refills", [0, 1, 2])
def test_no_lineage_exceeds_the_repair_bound(tmp_path: Path, attempts: int, refills: int) -> None:
    config = GhConfig(
        root=tmp_path,
        owner="owner",
        pr_automation=PrAutomationConfig(max_repair_attempts=attempts),
        branch_sync=BranchSyncConfig(max_self_heals=refills),
    )
    bound = attempts * (1 + refills)
    start = AutomationState("h0", "h0")
    seen: set[tuple[object, ...]] = set()
    frontier = [(start, 0)]
    most = 0
    while frontier:
        state, repairs = frontier.pop()
        head = state.current_sha
        key = (state.attempts, state.heals, state.review_sha == head, state.review_passed, repairs)
        if key in seen:
            continue
        seen.add(key)
        assert repairs <= bound
        most = max(most, repairs)
        measure = (refills - state.heals, attempts - state.attempts)
        for changes in (GREEN, RED, CONFLICT):
            request = _request(head, state, **changes)
            decision = PrAutomation.evaluate(
                request,
                config,
                expected_sha=head,
                stored=PrAutomation.parse_state(request["comments"]),
            )
            if decision.state == "review":
                for verdict in (True, False):
                    reviewed = PrAutomation.updated_state(
                        request, {"head_sha": head, "pass": verdict}, kind="review"
                    )
                    assert reviewed.attempts == state.attempts, "a review is free"
                    frontier.append((reviewed, repairs))
            elif decision.state in ("repair", "conflict"):
                pushed = f"h{repairs + 1}-{state.heals}"
                repaired = PrAutomation.updated_state(
                    request, {"head_sha": pushed, "fixable": True}, kind="repair"
                )
                assert (refills - repaired.heals, attempts - repaired.attempts) < measure
                frontier.append((repaired, repairs + 1))
                # An unfixable answer spends nothing and leaves the lineage to a person.
                stuck = PrAutomation.updated_state(
                    request, {"head_sha": head, "fixable": False}, kind="repair"
                )
                assert stuck.attempts == state.attempts
            elif decision.state == "blocked":
                refilled: list[str] = []
                forge = RecordingForge(
                    change_request_with_thread=(
                        {**request, "labels": [{"name": PrAutomation.EXHAUSTED_LABEL}]},
                        "",
                    ),
                    update_comment=lambda comment, body, sink=refilled: (
                        sink.append(body) or True,
                        "",
                    ),
                    remove_label=(True, ""),
                )
                if PrAutomation.self_heal(12, config, forge=forge)["healed"]:
                    healed = PrAutomation.parse_state([refilled[0]])
                    assert healed is not None
                    assert (refills - healed.heals, attempts - healed.attempts) < measure
                    frontier.append((healed, repairs))
    assert most == bound, "the search must reach the bound, or it proves nothing"
