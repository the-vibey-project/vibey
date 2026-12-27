# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime

from vibey.domain.engine.services.deployment_spec import DeploymentSpec
from vibey.domain.engine.services.interfaces.deployment_consent_interface import (
    DeploymentConsentInterface,
)


@dataclass(slots=True, frozen=True)
class DeploymentConsent(DeploymentConsentInterface):
    consent_id: str
    target_scope_digest: str
    granted_by: str
    granted_at: datetime
    explicit_mutation_authorized: bool = True

    def matches_spec(self, spec: DeploymentSpec) -> bool:
        return self.explicit_mutation_authorized and self.target_scope_digest == spec.scope_digest()
