# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass, field

from vibey.domain.engine.services.interfaces.azure_target_scope_interface import (
    AzureTargetScopeInterface,
)


@dataclass(slots=True, frozen=True)
class AzureTargetScope(AzureTargetScopeInterface):
    tenant_id: str
    subscription_id: str
    resource_group: str
    environment: str
    region: str
    provider: str = "openstack"
    tags: Mapping[str, str] = field(default_factory=dict)

    def digest(self) -> str:
        raw = (
            f"{self.provider}:{self.tenant_id}:{self.subscription_id}:{self.resource_group}:{self.environment}"
        ).encode()
        return hashlib.sha256(raw).hexdigest()
