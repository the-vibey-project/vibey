# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The consent check the in-process cloud adapters share, so none accepts what another refuses."""

from __future__ import annotations

from vibey.application.engine.models.mutation_not_authorized_error import MutationNotAuthorizedError
from vibey.domain.engine.services.deployment_consent import DeploymentConsent
from vibey.infrastructure.engine.services.interfaces.consent_guard_interface import (
    ConsentGuardInterface,
)


class ConsentGuard(ConsentGuardInterface):
    def require(self, consent: DeploymentConsent, expected_digest: str) -> None:
        if not consent.explicit_mutation_authorized:
            raise MutationNotAuthorizedError(
                "Mutation rejected: explicit mutation consent is not authorized."
            )
        if consent.target_scope_digest != expected_digest:
            raise MutationNotAuthorizedError(
                f"Mutation rejected: consent scope digest mismatch "
                f"(expected {expected_digest}, got {consent.target_scope_digest})."
            )
