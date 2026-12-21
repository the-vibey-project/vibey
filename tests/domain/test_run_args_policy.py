# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Tests for the run-args policy (ADR-0046 *Security impact*, issue #559)."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from uuid import UUID

import pytest

from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.run_purpose import RunPurpose
from vibey.domain.engine.services.interfaces.run_args_policy_interface import RunArgsPolicyInterface
from vibey.domain.engine.services.run_args_policy import RunArgsPolicy

policy = RunArgsPolicy()


def _request(**overrides: object) -> RunRequest:
    base = RunRequest(
        run_id=UUID(int=1),
        loop_id=Loop.SOVEREIGNLOOP,
        engine_id="sovereignloop",
        route_id=None,
        model_pin=None,
        purpose=RunPurpose.RUN,
        args=("run", "plan.md"),
        cwd="/work/repo",
        run_dir=None,
        supersedes=None,
        deadline_seconds=60,
        start_by=datetime(2026, 9, 22, 12, tzinfo=UTC),
        capture_output=False,
        requested_at=datetime(2026, 9, 22, 11, 59, tzinfo=UTC),
        caller="test",
    )
    return replace(base, **overrides)  # type: ignore[arg-type]


def _request_relative(**overrides: object) -> RunRequest:
    # `RunRequest` itself refuses a relative cwd, so the policy only sees one if a message is
    # built around that check; `object.__setattr__` is the frozen dataclass's own escape hatch.
    request = _request(**overrides)
    object.__setattr__(request, "cwd", "work/repo")
    return request


def test_a_valid_request_is_accepted() -> None:
    assert policy.reason_to_reject(_request(), root="/work") is None


def test_a_relative_cwd_is_refused() -> None:
    reason = policy.reason_to_reject(_request_relative(), root="/work")
    assert reason == "cwd must be an absolute path"


def test_a_cwd_outside_the_root_is_refused() -> None:
    reason = policy.reason_to_reject(_request(cwd="/other/repo"), root="/work")
    assert reason == "cwd /other/repo is outside the loop root /work"


def test_a_cwd_that_merely_shares_a_prefix_is_refused() -> None:
    reason = policy.reason_to_reject(_request(cwd="/work2/repo"), root="/work")
    assert reason == "cwd /work2/repo is outside the loop root /work"


@pytest.mark.parametrize("cwd", ["/work/../etc", "/work/repo/../../etc", "/../work"])
def test_a_cwd_that_climbs_out_with_dot_dot_is_refused(cwd: str) -> None:
    for root in ("/work", "/"):
        assert policy.reason_to_reject(_request(cwd=cwd), root=root) == (
            f"cwd {cwd} is outside the loop root {root}"
        )


def test_the_root_itself_is_a_valid_cwd() -> None:
    assert policy.reason_to_reject(_request(cwd="/work"), root="/work") is None


def test_the_default_root_admits_any_absolute_cwd() -> None:
    assert policy.reason_to_reject(_request(cwd="/anything/at/all"), root="/") is None


def test_a_root_with_a_trailing_slash_behaves_like_one_without() -> None:
    assert policy.reason_to_reject(_request(cwd="/work/repo"), root="/work/") is None
    assert policy.reason_to_reject(_request(cwd="/other"), root="/work/") == (
        "cwd /other is outside the loop root /work/"
    )


def test_a_run_dir_that_stays_inside_cwd_is_accepted() -> None:
    request = _request(run_dir=".sovereignloop/runs/r1")
    assert policy.reason_to_reject(request, root="/work") is None


def test_an_absolute_run_dir_is_refused() -> None:
    reason = policy.reason_to_reject(_request(run_dir="/etc/passwd"), root="/work")
    assert reason == "run_dir must not contain '..' or start with '/'"


@pytest.mark.parametrize("run_dir", ["../../etc", "a/../../b", "a//b"])
def test_a_run_dir_that_escapes_cwd_is_refused(run_dir: str) -> None:
    reason = policy.reason_to_reject(_request(run_dir=run_dir), root="/work")
    assert reason == "run_dir must not contain '..' or start with '/'"


def test_empty_args_is_refused() -> None:
    assert policy.reason_to_reject(_request(args=()), root="/work") == "args must not be empty"


def test_an_empty_argument_names_its_index() -> None:
    reason = policy.reason_to_reject(_request(args=("run", "", "plan.md")), root="/work")
    assert reason == "args[1] must not be an empty string"


def test_checks_run_in_the_documented_order() -> None:
    reason = policy.reason_to_reject(_request_relative(args=()), root="/work")
    assert reason == "cwd must be an absolute path"


def test_classes_satisfy_their_interfaces() -> None:
    assert isinstance(RunArgsPolicy(), RunArgsPolicyInterface)
    assert isinstance(RunArgsPolicy.run_args_policy(), RunArgsPolicyInterface)
