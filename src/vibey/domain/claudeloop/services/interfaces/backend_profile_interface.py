# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.claudeloop.services.interfaces.backend_identity_interface import (
        BackendIdentityInterface,
    )
    from vibey.domain.claudeloop.services.interfaces.backend_runtime_interface import (
        BackendRuntimeInterface,
    )


@runtime_checkable
class BackendProfileInterface(Protocol):
    """One validated ``[profiles.<name>]`` table."""

    name: str

    base_url: str

    auth_token: str

    auth_token_env: str

    cli_path: str

    @property
    def is_local(self) -> bool: ...

    @property
    def effective_cost_mode(self) -> str: ...

    def tier_models(self, *, low: str, medium: str, high: str) -> tuple[str, str, str]: ...

    def required_models(self) -> tuple[str, ...]: ...

    def check_model(self, model: str) -> None: ...

    def check_tools(self, *, web_search: bool, deep_research: bool) -> None: ...

    def identity(self, *, ambient_base_url: str = ...) -> BackendIdentityInterface: ...

    def env_overlay(self, *, auth_token: str) -> dict[str, str]: ...

    def runtime(
        self, *, auth_token: str, subscription_first: bool = ...
    ) -> BackendRuntimeInterface: ...
