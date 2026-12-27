# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Sequence
from dataclasses import dataclass

from vibey.domain.engine.models.cost_boundary import CostBoundary
from vibey.domain.engine.models.identity_authority import IdentityAuthority
from vibey.domain.engine.models.recovery_policy import RecoveryPolicy
from vibey.domain.engine.models.topology_config import TopologyConfig
from vibey.domain.engine.models.verification_contract import VerificationContract
from vibey.domain.engine.services.azure_target_scope import AzureTargetScope
from vibey.domain.engine.services.interfaces.deployment_spec_interface import (
    DeploymentSpecInterface,
)


@dataclass(slots=True, frozen=True)
class DeploymentSpec(DeploymentSpecInterface):
    spec_id: str
    version: str
    target_scope: AzureTargetScope
    identity: IdentityAuthority
    topology: TopologyConfig
    recovery_policy: RecoveryPolicy
    verification: VerificationContract
    cost_boundary: CostBoundary
    secret_references: Sequence[str] = ()

    def scope_digest(self) -> str:
        """Returns deterministic SHA256 hex digest of the target deployment scope."""
        return self.target_scope.digest()

    def validate(self) -> list[str]:
        """Validates that all mandatory fields are present and safe."""
        errors: list[str] = []

        if not self.spec_id.strip():
            errors.append("spec_id is required")
        if not self.version.strip():
            errors.append("version is required")

        t = self.target_scope
        if not t.tenant_id.strip():
            errors.append("tenant_id is required")
        if not t.subscription_id.strip():
            errors.append("subscription_id is required")
        if not t.resource_group.strip():
            errors.append("resource_group is required")
        if not t.environment.strip():
            errors.append("environment is required")
        if not t.region.strip():
            errors.append("region is required")
        if not t.provider.strip():
            errors.append("provider is required")
        for name, value in (
            ("provider", t.provider),
            ("tenant_id", t.tenant_id),
            ("subscription_id", t.subscription_id),
            ("resource_group", t.resource_group),
            ("environment", t.environment),
            ("region", t.region),
        ):
            if ":" in value:
                errors.append(f"{name} must not contain ':'")

        ident = self.identity
        if not ident.identity_type.strip():
            errors.append("identity_type is required")
        if not ident.principal_id.strip():
            errors.append("principal_id is required")

        top = self.topology
        if not top.service_type.strip():
            errors.append("service_type is required")
        if not top.iac_provider.strip():
            errors.append("iac_provider is required")
        if not top.sku.strip():
            errors.append("sku is required")

        rec = self.recovery_policy
        if not rec.progressive_exposure.strip():
            errors.append("progressive_exposure is required")

        ver = self.verification
        if not ver.health_endpoint.strip():
            errors.append("health_endpoint is required")
        if ver.bake_window_seconds < 0:
            errors.append("bake_window_seconds must be >= 0")

        cost = self.cost_boundary
        if cost.max_monthly_budget_usd < 0:
            errors.append("max_monthly_budget_usd must be >= 0")
        if cost.max_deployment_cost_usd < 0:
            errors.append("max_deployment_cost_usd must be >= 0")

        for ref in self.secret_references:
            ref_lower = ref.lower().strip()
            # Allowed secret reference schemes
            valid_prefixes = (
                "@microsoft.keyvault",
                "keyvault:",
                "vault:",
                "ref:",
                "kv:",
            )
            if not any(ref_lower.startswith(prefix) for prefix in valid_prefixes):
                errors.append(
                    f"Secret reference '{ref}' appears to be a raw secret value or invalid scheme. "
                    "Must be an approved Key Vault reference URI."
                )

        return errors

    def is_valid(self) -> bool:
        return len(self.validate()) == 0
