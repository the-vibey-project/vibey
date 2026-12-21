# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A deployment spec as a ledger payload and back, with a content digest (issue #510)."""

import copy
import dataclasses
import json

import pytest

from vibey.domain.engine.contracts.invalid_deployment_payload import InvalidDeploymentPayload
from vibey.domain.engine.models.cost_boundary import CostBoundary
from vibey.domain.engine.models.identity_authority import IdentityAuthority
from vibey.domain.engine.models.recovery_policy import RecoveryPolicy
from vibey.domain.engine.models.topology_config import TopologyConfig
from vibey.domain.engine.models.verification_contract import VerificationContract
from vibey.domain.engine.models.vibey_error import VibeyError
from vibey.domain.engine.services.azure_target_scope import AzureTargetScope
from vibey.domain.engine.services.deployment_codec import DeploymentCodec
from vibey.domain.engine.services.deployment_spec import DeploymentSpec
from vibey.domain.engine.services.deployment_spec_codec import DeploymentSpecCodec
from vibey.domain.engine.services.interfaces.deployment_spec_codec_interface import (
    DeploymentSpecCodecInterface,
)
from vibey.domain.engine.services.ledger import Ledger

CODEC = DeploymentSpecCodec()


def _spec() -> DeploymentSpec:
    return DeploymentSpec(
        spec_id="dep-abc-c1",
        version="1",
        target_scope=AzureTargetScope(
            "t-1",
            "s-1",
            "rg-one",
            "dev",
            "RegionOne",
            provider="openstack",
            tags={"owner": "vibey"},
        ),
        identity=IdentityAuthority("managed_identity", "p-1", ("reader",)),
        topology=TopologyConfig("container_app", "heat", "m1.small", instances=2),
        recovery_policy=RecoveryPolicy("canary"),
        verification=VerificationContract("/health", ("curl /health",), 30),
        cost_boundary=CostBoundary(100.0, 10.0),
        secret_references=("vault:app/db",),
    )


def _payload() -> dict[str, object]:
    return CODEC.to_payload(_spec())


def test_round_trip_returns_an_equal_spec() -> None:
    assert CODEC.from_payload(CODEC.to_payload(_spec())) == _spec()


def test_the_payload_is_plain_json() -> None:
    payload = CODEC.to_payload(_spec())
    assert json.loads(json.dumps(payload)) == payload
    scope = payload["target_scope"]
    assert isinstance(scope, dict) and scope["provider"] == "openstack"
    assert payload["secret_references"] == ["vault:app/db"]


def test_the_digest_is_the_ledgers_hash_of_the_payload() -> None:
    assert CODEC.digest(_spec()) == Ledger.digest_event(CODEC.to_payload(_spec()))


def test_the_digest_tells_same_id_specs_apart() -> None:
    spec = _spec()
    bigger = dataclasses.replace(spec, topology=dataclasses.replace(spec.topology, instances=3))
    assert bigger.spec_id == spec.spec_id
    assert CODEC.digest(bigger) != CODEC.digest(spec)
    assert CODEC.digest(_spec()) == CODEC.digest(spec)


def test_optional_sequences_default_empty() -> None:
    payload = _payload()
    del payload["secret_references"]
    for table, key in (
        ("target_scope", "tags"),
        ("identity", "approved_roles"),
        ("verification", "smoke_tests"),
    ):
        inner = payload[table]
        assert isinstance(inner, dict)
        del inner[key]
    spec = CODEC.from_payload(payload)
    assert spec.secret_references == () and spec.identity.approved_roles == ()
    assert spec.verification.smoke_tests == () and dict(spec.target_scope.tags) == {}


def test_extra_keys_are_ignored() -> None:
    payload = _payload()
    payload["future"] = 1
    topology = payload["topology"]
    assert isinstance(topology, dict)
    topology["future"] = "x"
    assert CODEC.from_payload(payload) == _spec()


def _without(path: str) -> dict[str, object]:
    payload = copy.deepcopy(_payload())
    *parents, last = path.split(".")
    node: dict[str, object] = payload
    for parent in parents:
        inner = node[parent]
        assert isinstance(inner, dict)
        node = inner
    del node[last]
    return payload


def _set(path: str, value: object) -> dict[str, object]:
    payload = copy.deepcopy(_payload())
    *parents, last = path.split(".")
    node: dict[str, object] = payload
    for parent in parents:
        inner = node[parent]
        assert isinstance(inner, dict)
        node = inner
    node[last] = value
    return payload


_VIOLATIONS: list[tuple[dict[str, object], str]] = [
    (_without("target_scope.region"), "target_scope.region is missing"),
    (_without("target_scope.provider"), "target_scope.provider is missing"),
    (_without("spec_id"), "spec_id is missing"),
    (_without("cost_boundary"), "cost_boundary is missing"),
    (_set("spec_id", 5), "spec_id must be a string"),
    (_set("topology.instances", True), "topology.instances must be an integer"),
    (_set("topology.instances", "2"), "topology.instances must be an integer"),
    (
        _set("recovery_policy.max_rollback_attempts", 1.5),
        "recovery_policy.max_rollback_attempts must be an integer",
    ),
    (_set("topology.tls_enabled", "yes"), "topology.tls_enabled must be a boolean"),
    (
        _set("cost_boundary.max_monthly_budget_usd", "10"),
        "cost_boundary.max_monthly_budget_usd must be a number",
    ),
    (
        _set("cost_boundary.max_deployment_cost_usd", True),
        "cost_boundary.max_deployment_cost_usd must be a number",
    ),
    (_set("identity", []), "identity must be a table"),
    (_set("verification.smoke_tests", [1]), "verification.smoke_tests must be a list of strings"),
    (
        _set("verification.smoke_tests", "curl"),
        "verification.smoke_tests must be a list of strings",
    ),
    (_set("secret_references", {"a": "b"}), "secret_references must be a list of strings"),
    (_set("target_scope.tags", {"a": 1}), "target_scope.tags must map strings to strings"),
    (_set("target_scope.tags", {1: "a"}), "target_scope.tags must map strings to strings"),
    (_set("target_scope.tags", ["a"]), "target_scope.tags must map strings to strings"),
]


@pytest.mark.parametrize(("payload", "problem"), _VIOLATIONS, ids=[p for _, p in _VIOLATIONS])
def test_every_violation_names_its_path(payload: dict[str, object], problem: str) -> None:
    with pytest.raises(InvalidDeploymentPayload) as raised:
        CODEC.from_payload(payload)
    assert str(raised.value) == f"deployment spec payload: {problem}"
    assert isinstance(raised.value, VibeyError)


def test_integer_budgets_become_floats() -> None:
    spec = CODEC.from_payload(_set("cost_boundary.max_monthly_budget_usd", 100))
    assert spec.cost_boundary.max_monthly_budget_usd == 100.0
    assert isinstance(spec.cost_boundary.max_monthly_budget_usd, float)


def test_the_codec_satisfies_its_interface() -> None:
    assert isinstance(DeploymentCodec.deployment_spec_codec(), DeploymentSpecCodecInterface)
    assert isinstance(DeploymentSpecCodec(), DeploymentSpecCodecInterface)
