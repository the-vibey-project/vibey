# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Why a session has no web travels in the one name it is given, `VIBEY_WEB_STATE`, as a fixed
reason name after `none:` (SP-LOOPS Phase 6, Task 6): its `vibey search` says the true reason,
never "no hub is running" when one is."""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from vibey.domain.engine.models.session_web_state import SessionWebState
from vibey.domain.engine.services.interfaces.no_web_reasons_interface import NoWebReasonsInterface
from vibey.domain.engine.services.no_web_reasons import NoWebReasons


def test_it_meets_its_seam() -> None:
    assert isinstance(NoWebReasons.no_web_reasons(), NoWebReasonsInterface)


def test_the_session_names_are_the_familys_own() -> None:
    from vibey.capabilities.runners.models.web_grant_names import WebGrantNames

    assert (
        SessionWebState.HUB_URL_VARIABLE,
        SessionWebState.TOKEN_FILE_VARIABLE,
        SessionWebState.STATE_VARIABLE,
    ) == (
        WebGrantNames.HUB_URL_NAME,
        WebGrantNames.TOKEN_FILE_NAME,
        WebGrantNames.STATE_NAME,
    )


@pytest.mark.parametrize(
    ("reason", "state"),
    [
        (SessionWebState.NO_HUB, "none:no-hub"),
        (SessionWebState.NO_RUN_FOLDER, "none:no-run-folder"),
        (SessionWebState.NO_TOKEN, "none:no-token"),
        (SessionWebState.NOT_GIVEN, "none:not-given"),
    ],
)
def test_each_fixed_reason_has_its_own_name_and_reads_back(reason: str, state: str) -> None:
    assert NoWebReasons.no_web_reasons().state(reason) == state
    assert NoWebReasons.no_web_reasons().reason(state) == reason
    assert NoWebReasons.no_web_reasons().reason(f"  {state} ") == reason


def test_the_four_reasons_are_distinct_texts() -> None:
    texts = [
        SessionWebState.NO_HUB,
        SessionWebState.NO_RUN_FOLDER,
        SessionWebState.NO_TOKEN,
        SessionWebState.NOT_GIVEN,
        SessionWebState.UNSAID,
    ]
    assert len(set(texts)) == len(texts)
    assert set(NoWebReasons.REASON_NAMES) == {"no-hub", "no-run-folder", "no-token", "not-given"}


def test_a_reason_that_is_not_one_of_the_fixed_ones_is_never_put_in_the_environment() -> None:
    """Free text never reaches a session's environment: only a fixed name, or bare `none`."""
    assert NoWebReasons.no_web_reasons().state("something the worker made up") == "none"


@pytest.mark.parametrize("state", ["none", "none:", "none:no-such-reason", "none:NO-HUB"])
def test_a_bare_or_unknown_none_says_no_more_than_it_knows(state: str) -> None:
    assert NoWebReasons.no_web_reasons().reason(state) == SessionWebState.UNSAID


@pytest.mark.parametrize("state", ["", "  ", "hub", "nonesuch", "None", "no-hub"])
def test_anything_that_is_not_none_is_not_a_no_web_state(state: str) -> None:
    assert NoWebReasons.no_web_reasons().reason(state) is None


@given(st.text(max_size=40))
def test_reading_any_value_never_raises_and_never_repeats_it(value: str) -> None:
    reason = NoWebReasons().reason(value)
    assert reason is None or reason in {
        SessionWebState.NO_HUB,
        SessionWebState.NO_RUN_FOLDER,
        SessionWebState.NO_TOKEN,
        SessionWebState.NOT_GIVEN,
        SessionWebState.UNSAID,
    }
