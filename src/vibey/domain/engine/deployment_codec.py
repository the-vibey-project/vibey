# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A deployment spec as a ledger payload and back, with a content digest (gap C5, 7.c).

`vibey deploy rollback` returns to the last accepted deployment state, and that state is a
`DeploymentSpec`. The thorough ledger (7.c) is where an accepted spec belongs, so both the writer and
the reader of that record need one pure codec, and a digest that tells two specs apart when their ids
match (a verification-to-design loop in one cycle re-synthesizes a different spec under the same id).

Pure: no I/O. The hash is the ledger's own `digest_event`, so there is one canonical hash.
"""

from collections.abc import Mapping, Sequence
from typing import Final

from vibey.domain.engine.deployment import (
    AzureTargetScope,
    CostBoundary,
    DeploymentSpec,
    IdentityAuthority,
    RecoveryPolicy,
    TopologyConfig,
    VerificationContract,
)
from vibey.domain.engine.errors import VibeyError
from vibey.domain.engine.interfaces.deployment_codec_interface import DeploymentSpecCodecInterface
from vibey.domain.engine.ledger import digest_event

type _Table = Mapping[str, object]


class InvalidDeploymentPayload(VibeyError):
    """A deployment spec payload that is not one: a missing key or a value of the wrong type.
    The message names the path at fault. An exception type, so it has no interface beside it."""


class DeploymentSpecCodec:
    """Writes a `DeploymentSpec` as a JSON-safe payload, reads it back, and digests it.

    This duplicates the parsing in `infrastructure/deploy/state_repository.py` on purpose: the
    application layer cannot import infrastructure, and it is the application that records and reads
    the accepted spec (sub-doctrine 10.e). Moving the repository onto this codec is a later
    convergence. Secrets never enter it: `secret_references` are references, validated as such by the
    spec, never values. Stateless.
    """

    def to_payload(self, spec: DeploymentSpec) -> dict[str, object]:
        scope, ident, top = spec.target_scope, spec.identity, spec.topology
        recovery, check, cost = spec.recovery_policy, spec.verification, spec.cost_boundary
        return {
            "spec_id": spec.spec_id,
            "version": spec.version,
            "target_scope": {
                "tenant_id": scope.tenant_id,
                "subscription_id": scope.subscription_id,
                "resource_group": scope.resource_group,
                "environment": scope.environment,
                "region": scope.region,
                "provider": scope.provider,
                "tags": dict(scope.tags),
            },
            "identity": {
                "identity_type": ident.identity_type,
                "principal_id": ident.principal_id,
                "approved_roles": list(ident.approved_roles),
            },
            "topology": {
                "service_type": top.service_type,
                "iac_provider": top.iac_provider,
                "sku": top.sku,
                "instances": top.instances,
                "ingress_enabled": top.ingress_enabled,
                "tls_enabled": top.tls_enabled,
            },
            "recovery_policy": {
                "progressive_exposure": recovery.progressive_exposure,
                "auto_rollback_on_health_failure": recovery.auto_rollback_on_health_failure,
                "max_rollback_attempts": recovery.max_rollback_attempts,
            },
            "verification": {
                "health_endpoint": check.health_endpoint,
                "smoke_tests": list(check.smoke_tests),
                "bake_window_seconds": check.bake_window_seconds,
            },
            "cost_boundary": {
                "max_monthly_budget_usd": cost.max_monthly_budget_usd,
                "max_deployment_cost_usd": cost.max_deployment_cost_usd,
            },
            "secret_references": list(spec.secret_references),
        }

    def from_payload(self, payload: Mapping[str, object]) -> DeploymentSpec:
        scope = self._table(payload, "target_scope", "target_scope")
        ident = self._table(payload, "identity", "identity")
        top = self._table(payload, "topology", "topology")
        recovery = self._table(payload, "recovery_policy", "recovery_policy")
        check = self._table(payload, "verification", "verification")
        cost = self._table(payload, "cost_boundary", "cost_boundary")
        return DeploymentSpec(
            spec_id=self._text(payload, "spec_id", "spec_id"),
            version=self._text(payload, "version", "version"),
            target_scope=AzureTargetScope(
                tenant_id=self._text(scope, "tenant_id", "target_scope.tenant_id"),
                subscription_id=self._text(
                    scope, "subscription_id", "target_scope.subscription_id"
                ),
                resource_group=self._text(scope, "resource_group", "target_scope.resource_group"),
                environment=self._text(scope, "environment", "target_scope.environment"),
                region=self._text(scope, "region", "target_scope.region"),
                provider=self._text(scope, "provider", "target_scope.provider"),
                tags=self._tags(scope, "tags", "target_scope.tags"),
            ),
            identity=IdentityAuthority(
                identity_type=self._text(ident, "identity_type", "identity.identity_type"),
                principal_id=self._text(ident, "principal_id", "identity.principal_id"),
                approved_roles=self._strings(ident, "approved_roles", "identity.approved_roles"),
            ),
            topology=TopologyConfig(
                service_type=self._text(top, "service_type", "topology.service_type"),
                iac_provider=self._text(top, "iac_provider", "topology.iac_provider"),
                sku=self._text(top, "sku", "topology.sku"),
                instances=self._integer(top, "instances", "topology.instances"),
                ingress_enabled=self._flag(top, "ingress_enabled", "topology.ingress_enabled"),
                tls_enabled=self._flag(top, "tls_enabled", "topology.tls_enabled"),
            ),
            recovery_policy=RecoveryPolicy(
                progressive_exposure=self._text(
                    recovery, "progressive_exposure", "recovery_policy.progressive_exposure"
                ),
                auto_rollback_on_health_failure=self._flag(
                    recovery,
                    "auto_rollback_on_health_failure",
                    "recovery_policy.auto_rollback_on_health_failure",
                ),
                max_rollback_attempts=self._integer(
                    recovery, "max_rollback_attempts", "recovery_policy.max_rollback_attempts"
                ),
            ),
            verification=VerificationContract(
                health_endpoint=self._text(
                    check, "health_endpoint", "verification.health_endpoint"
                ),
                smoke_tests=self._strings(check, "smoke_tests", "verification.smoke_tests"),
                bake_window_seconds=self._integer(
                    check, "bake_window_seconds", "verification.bake_window_seconds"
                ),
            ),
            cost_boundary=CostBoundary(
                max_monthly_budget_usd=self._number(
                    cost, "max_monthly_budget_usd", "cost_boundary.max_monthly_budget_usd"
                ),
                max_deployment_cost_usd=self._number(
                    cost, "max_deployment_cost_usd", "cost_boundary.max_deployment_cost_usd"
                ),
            ),
            secret_references=self._strings(payload, "secret_references", "secret_references"),
        )

    def digest(self, spec: DeploymentSpec) -> str:
        """The ledger's own canonical hash of the payload: equal specs digest equal, and two specs
        that share an id but differ anywhere digest differently."""
        return digest_event(self.to_payload(spec))

    # -- reading ---------------------------------------------------------------------------

    @staticmethod
    def _refuse(path: str, problem: str) -> InvalidDeploymentPayload:
        return InvalidDeploymentPayload(f"deployment spec payload: {path} {problem}")

    def _required(self, table: _Table, key: str, path: str) -> object:
        if key not in table:
            raise self._refuse(path, "is missing")
        return table[key]

    def _table(self, table: _Table, key: str, path: str) -> _Table:
        value = self._required(table, key, path)
        if not isinstance(value, Mapping):
            raise self._refuse(path, "must be a table")
        return value

    def _text(self, table: _Table, key: str, path: str) -> str:
        value = self._required(table, key, path)
        if not isinstance(value, str):
            raise self._refuse(path, "must be a string")
        return value

    def _integer(self, table: _Table, key: str, path: str) -> int:
        value = self._required(table, key, path)
        # bool is an int subclass; `true` is not a count.
        if isinstance(value, bool) or not isinstance(value, int):
            raise self._refuse(path, "must be an integer")
        return value

    def _flag(self, table: _Table, key: str, path: str) -> bool:
        value = self._required(table, key, path)
        if not isinstance(value, bool):
            raise self._refuse(path, "must be a boolean")
        return value

    def _number(self, table: _Table, key: str, path: str) -> float:
        value = self._required(table, key, path)
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise self._refuse(path, "must be a number")
        return float(value)

    def _strings(self, table: _Table, key: str, path: str) -> tuple[str, ...]:
        if key not in table:
            return ()
        value = table[key]
        if not isinstance(value, Sequence) or isinstance(value, str):
            raise self._refuse(path, "must be a list of strings")
        if not all(isinstance(item, str) for item in value):
            raise self._refuse(path, "must be a list of strings")
        return tuple(value)

    def _tags(self, table: _Table, key: str, path: str) -> dict[str, str]:
        if key not in table:
            return {}
        value = table[key]
        if not isinstance(value, Mapping) or not all(
            isinstance(name, str) and isinstance(item, str) for name, item in value.items()
        ):
            raise self._refuse(path, "must map strings to strings")
        return dict(value)


DEPLOYMENT_SPEC_CODEC: Final[DeploymentSpecCodecInterface] = DeploymentSpecCodec()
"""The codec every writer and reader of an accepted spec shares. Stateless, so one instance serves."""
