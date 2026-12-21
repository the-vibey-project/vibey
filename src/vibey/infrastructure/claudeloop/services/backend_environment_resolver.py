# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import os
from collections.abc import Mapping

from vibey.domain.claudeloop.models.backend_profile_error import BackendProfileError
from vibey.domain.claudeloop.services.interfaces.backend_identity_interface import (
    BackendIdentityInterface,
)
from vibey.domain.claudeloop.services.interfaces.backend_profile_interface import (
    BackendProfileInterface,
)
from vibey.domain.claudeloop.services.interfaces.backend_runtime_interface import (
    BackendRuntimeInterface,
)
from vibey.infrastructure.claudeloop.services.interfaces.backend_environment_resolver_interface import (
    BackendEnvironmentResolverInterface,
)


class BackendEnvironmentResolver(BackendEnvironmentResolverInterface):
    """Resolves a profile against the process environment: the token a local
    profile sends, and the identity recorded for resume safety."""

    def __init__(
        self, environ: Mapping[str, str] | None = None, *, allow_api_key: bool = False
    ) -> None:
        self._environ: Mapping[str, str] = os.environ if environ is None else environ
        # The paid API key is used only when the operator asks for it (--allow-api-key).
        self._allow_api_key = allow_api_key

    def auth_token(self, profile: BackendProfileInterface) -> str:
        if not profile.is_local:
            return ""
        if profile.auth_token_env:
            value = self._environ.get(profile.auth_token_env, "")
            if not value.strip():
                raise BackendProfileError(
                    f"profile {profile.name!r} reads its token from "
                    f"${profile.auth_token_env}, which is unset or empty"
                )
            return value
        return profile.auth_token

    def try_auth_token(self, profile: BackendProfileInterface) -> str | None:
        try:
            return self.auth_token(profile)
        except BackendProfileError:
            return None

    def runtime(self, profile: BackendProfileInterface) -> BackendRuntimeInterface:
        subscription_first = not self._allow_api_key and self.identity(profile).kind == "anthropic"
        return profile.runtime(
            auth_token=self.auth_token(profile), subscription_first=subscription_first
        )

    def identity(self, profile: BackendProfileInterface) -> BackendIdentityInterface:
        return profile.identity(ambient_base_url=self._environ.get("ANTHROPIC_BASE_URL", ""))
