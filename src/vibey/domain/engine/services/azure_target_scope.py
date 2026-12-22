# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import ClassVar

from vibey.domain.engine.services.interfaces.azure_target_scope_interface import (
    AzureTargetScopeInterface,
)


@dataclass(slots=True, frozen=True)
class AzureTargetScope(AzureTargetScopeInterface):
    # Consents recorded before the provider joined the digest hash the four-field form
    # `tenant:subscription:resource_group:environment`, and every one of them is an Azure
    # consent: Azure was the only cloud then. An Azure scope keeps that form so those consents
    # still match; every other provider hashes the provider first and the region last, because
    # there the region picks a different deployment and a consent must not carry across.
    # `DeploymentSpec.validate()` forbids ':' in every digested field, so the forms cannot collide.
    LEGACY_DIGEST_PROVIDER: ClassVar[str] = "azure"

    tenant_id: str
    subscription_id: str
    resource_group: str
    environment: str
    region: str
    provider: str = "openstack"
    tags: Mapping[str, str] = field(default_factory=dict)

    def digest(self) -> str:
        fields: tuple[str, ...] = (
            self.tenant_id,
            self.subscription_id,
            self.resource_group,
            self.environment,
        )
        if self.provider != self.LEGACY_DIGEST_PROVIDER:
            fields = (self.provider, *fields, self.region)
        return hashlib.sha256(":".join(fields).encode()).hexdigest()
