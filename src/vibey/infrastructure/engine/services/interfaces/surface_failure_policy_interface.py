# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which failures a surface lane retries."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from vibey.infrastructure.bootstrap.services.interfaces.async_retry_interface import (
    AsyncRetryInterface,
)

if TYPE_CHECKING:
    from vibey.domain.engine.models.operation_spec import OperationSpec
    from vibey.domain.engine.models.surfaces_config import SurfacesConfig
    from vibey.infrastructure.engine.models.failure_verdict import FailureVerdict


@runtime_checkable
class SurfaceFailurePolicyInterface(Protocol):
    def classify(self, spec: OperationSpec, exc: BaseException) -> FailureVerdict:
        """What to do about ``exc`` from the operation ``spec``."""
        ...

    def before_sent(self, exc: BaseException) -> bool:
        """Whether the failure happened before anything was sent."""
        ...

    def transient(self, exc: BaseException) -> bool:
        """Whether the same request could well succeed later."""
        ...

    def retry_for(
        self,
        spec: OperationSpec,
        settings: SurfacesConfig,
        *,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> AsyncRetryInterface:
        """The retry that runs ``spec``'s attempts."""
        ...
