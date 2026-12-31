# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The one path every answer to a gate takes (`application/gate_answer.py`)."""

from uuid import UUID, uuid4

import pytest

from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.services.gate_answer_service import GateAnswerService
from vibey.application.engine.services.interfaces.gate_answer_service_interface import (
    GateAnswerServiceInterface,
)
from vibey.domain.engine.models.caller import Caller
from vibey.domain.engine.models.gate_already_answered import GateAlreadyAnswered
from vibey.domain.engine.models.invalid_actor_label import InvalidActorLabel
from vibey.domain.engine.models.invalid_answer import InvalidAnswer
from vibey.domain.engine.models.unknown_gate import UnknownGate

from .fakes import FakeHumanGateRepository


class _Caller:
    def current(self) -> Caller:
        return Caller(uid=501, name="adam")


async def _open_gate(gates: FakeHumanGateRepository) -> UUID:
    raised = await gates.raise_gate(
        uuid4(), uuid4(), HumanGateRequest(kind="approval", prompt="go?")
    )
    return raised.gate_id


def _service(gates: FakeHumanGateRepository) -> GateAnswerService:
    return GateAnswerService(gates=gates, caller=_Caller())


def test_the_service_satisfies_its_interface() -> None:
    assert isinstance(_service(FakeHumanGateRepository()), GateAnswerServiceInterface)


async def test_an_answer_records_the_account_when_no_one_is_named() -> None:
    gates = FakeHumanGateRepository()
    gate_id = await _open_gate(gates)

    outcome = await _service(gates).answer(gate_id, {"choice": "yes"})

    assert not outcome.replayed
    assert outcome.record.answered_by == "adam"
    assert outcome.record.answer == {"choice": "yes"}
    assert outcome.record.answer_request_id is not None
    assert gates.accounts[gate_id] == "adam"


async def test_a_named_answerer_is_recorded_with_the_account_beside_it() -> None:
    gates = FakeHumanGateRepository()
    gate_id = await _open_gate(gates)

    outcome = await _service(gates).answer(gate_id, {"choice": "yes"}, by=" vibey-vscode ")

    assert outcome.record.answered_by == "vibey-vscode"
    assert gates.accounts[gate_id] == "adam"


async def test_the_same_request_again_is_a_no_op_success() -> None:
    gates = FakeHumanGateRepository()
    gate_id = await _open_gate(gates)
    service = _service(gates)

    first = await service.answer(gate_id, {"choice": "yes"}, request_id="r-1")
    again = await service.answer(gate_id, {"choice": "yes"}, request_id="r-1")

    assert not first.replayed
    assert again.replayed
    assert again.record == first.record


async def test_a_second_request_is_refused_and_the_first_answer_stands() -> None:
    gates = FakeHumanGateRepository()
    gate_id = await _open_gate(gates)
    service = _service(gates)
    await service.answer(gate_id, {"choice": "yes"})

    with pytest.raises(GateAlreadyAnswered) as refused:
        await service.answer(gate_id, {"choice": "no"})

    assert refused.value.answered_by == "adam"
    assert not refused.value.same_request
    stored = next(g for g in gates.raised if g.gate_id == gate_id)
    assert stored.answer == {"choice": "yes"}


async def test_the_same_request_id_with_a_different_answer_is_refused() -> None:
    gates = FakeHumanGateRepository()
    gate_id = await _open_gate(gates)
    service = _service(gates)
    await service.answer(gate_id, {"choice": "yes"}, request_id="r-1")

    with pytest.raises(GateAlreadyAnswered, match="already used for a different answer") as refused:
        await service.answer(gate_id, {"choice": "no"}, request_id="r-1")

    assert refused.value.same_request


async def test_bad_labels_and_request_ids_are_refused_before_anything_is_written() -> None:
    gates = FakeHumanGateRepository()
    gate_id = await _open_gate(gates)
    service = _service(gates)

    with pytest.raises(InvalidActorLabel):
        await service.answer(gate_id, {"choice": "yes"}, by="\n")
    with pytest.raises(InvalidAnswer):
        await service.answer(gate_id, {"choice": "yes"}, request_id="has space")

    assert "answer" not in gates.calls


async def test_an_unknown_gate_is_refused() -> None:
    with pytest.raises(UnknownGate):
        await _service(FakeHumanGateRepository()).answer(uuid4(), {"choice": "yes"})


def test_a_derived_request_id_is_the_domain_policy_s() -> None:
    gate_id = uuid4()
    service = _service(FakeHumanGateRepository())
    assert service.derived_request_id("operator", gate_id, {"a": 1}) == service.derived_request_id(
        "operator", gate_id, {"a": 1}
    )


async def test_a_plan_review_gate_refuses_anything_but_choice_build() -> None:
    """`--verdict accept` was recorded, then the same gate was raised with no reason."""
    gates = FakeHumanGateRepository()
    raised = await gates.raise_gate(
        uuid4(), uuid4(), HumanGateRequest(kind="plan_review", prompt="go?", options=("build",))
    )
    service = _service(gates)

    for wrong in ({"verdict": "accept"}, {"choice": "accept"}):
        with pytest.raises(InvalidAnswer, match="--choice build"):
            await service.answer(raised.gate_id, wrong)

    outcome = await service.answer(raised.gate_id, {"choice": "build"}, request_id="r-1")
    assert outcome.record.answer == {"choice": "build"}
    assert (await service.answer(raised.gate_id, {"choice": "build"}, request_id="r-1")).replayed


async def test_an_unknown_gate_is_still_reported_as_unknown() -> None:
    with pytest.raises(UnknownGate):
        await _service(FakeHumanGateRepository()).answer(uuid4(), {"verdict": "accept"})
