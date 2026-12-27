# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.claudeloop.services.interfaces.backend_identity_interface import (
        BackendIdentityInterface,
    )
    from vibey.domain.claudeloop.services.interfaces.backend_profile_interface import (
        BackendProfileInterface,
    )
    from vibey.domain.claudeloop.services.interfaces.backend_runtime_interface import (
        BackendRuntimeInterface,
    )


@runtime_checkable
class BackendEnvironmentResolverInterface(Protocol):
    def auth_token(self, profile: BackendProfileInterface) -> str:
        """The token a local profile sends. Raises when ``auth_token_env`` is unset."""
        ...

    def try_auth_token(self, profile: BackendProfileInterface) -> str | None: ...

    def runtime(self, profile: BackendProfileInterface) -> BackendRuntimeInterface: ...

    def identity(self, profile: BackendProfileInterface) -> BackendIdentityInterface: ...
