# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from uuid import UUID

from vibey.application.engine.services.interfaces.deploy_design_handler_interface import (
    DeployDesignHandlerInterface,
)
from vibey.domain.engine.models.cost_boundary import CostBoundary
from vibey.domain.engine.models.deploy_config import DeployConfig
from vibey.domain.engine.models.identity_authority import IdentityAuthority
from vibey.domain.engine.models.recovery_policy import RecoveryPolicy
from vibey.domain.engine.models.topology_config import TopologyConfig
from vibey.domain.engine.models.verification_contract import VerificationContract
from vibey.domain.engine.services.azure_target_scope import AzureTargetScope
from vibey.domain.engine.services.deployment_spec import DeploymentSpec


class DeployDesignHandler(DeployDesignHandlerInterface):
    """Phase ④ DEPLOY DESIGN interview and synthesis handlers (Milestone 10 task 10.3).

    The `jobs` collaborators are keyword-only with a None default on both
    handlers: when absent the handlers behave exactly as before (the protected
    system test drives each stage manually), and when present -- as the full
    worker wires them -- each stage enqueues its successor so the deploy design
    chain advances unattended: interview -> synthesize -> spec.
    """

    @staticmethod
    def build_deployment_spec(
        *,
        project_id: UUID,
        cycle: int,
        answers: Mapping[str, object],
        deploy: DeployConfig | None = None,
    ) -> DeploymentSpec:
        """Synthesizes the DeploymentSpec from the elicitation answers.

        The cloud is the project's declared `[deploy].target` (sub-doctrine 8.b: self-hosted
        OpenStack unless a paid cloud is declared; `None` means `DeployConfig()`). It is never an
        interview answer: an answer key "provider" is ignored, so only the declaration picks the
        cloud. The region and IaC format default from that target and `[deploy].iac`, and an
        answer may still override them. "accept_defaults" supplies none of the cloud
        identifiers, so the tenant, subscription and resource-group defaults below are
        deliberately visible placeholders -- fine for the in-memory adapter and the faked
        harness, and exactly the values a real cloud run must override.
        """
        config = deploy if deploy is not None else DeployConfig()

        def _get(key: str, default: str) -> str:
            return str(answers.get(key, default))

        return DeploymentSpec(
            spec_id=f"dep-{project_id.hex[:8]}-c{cycle}",
            version="1",
            target_scope=AzureTargetScope(
                tenant_id=_get("tenant_id", "default-tenant"),
                subscription_id=_get("subscription_id", "default-subscription"),
                resource_group=_get("resource_group", f"rg-vibey-{project_id.hex[:8]}"),
                environment=_get("environment", "dev"),
                region=_get("region", DeployConfig.REGION_BY_TARGET[config.target]),
                provider=config.target,
            ),
            identity=IdentityAuthority(
                identity_type=_get("identity_type", "managed_identity"),
                principal_id=_get("principal_id", "default-principal"),
            ),
            topology=TopologyConfig(
                service_type=_get("service_type", "container_app"),
                iac_provider=_get("iac_provider", config.iac),
                sku=_get("sku", "consumption"),
            ),
            recovery_policy=RecoveryPolicy(
                progressive_exposure=_get("progressive_exposure", "canary")
            ),
            verification=VerificationContract(),
            cost_boundary=CostBoundary(
                max_monthly_budget_usd=float(str(answers.get("max_monthly_budget_usd", 100.0))),
                max_deployment_cost_usd=float(str(answers.get("max_deployment_cost_usd", 10.0))),
            ),
        )
