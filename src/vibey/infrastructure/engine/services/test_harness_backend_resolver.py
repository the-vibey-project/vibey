# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Awaitable, Callable
from typing import ClassVar

from vibey.infrastructure.engine.models.test_harness_not_configured import TestHarnessNotConfigured
from vibey.infrastructure.engine.services.interfaces.test_harness_backend_resolver_interface import (
    TestHarnessBackendResolverInterface,
)


class TestHarnessBackendResolver(TestHarnessBackendResolverInterface):
    """Which backend a test run uses (ADR-0045 section 3). `auto` degrades to the machine lock
    and says why (10.f); `rabbitmq` never degrades; `local` never touches the broker."""

    __test__ = False

    NOT_CONFIGURED: ClassVar[str] = (
        "the rabbitmq test-harness backend needs a broker URL: export "
        "VIBEY_BUS_AMQP_URL=amqp://USER:PASS@HOST:5672/ or export VIBEY_HARNESS_BACKEND=local"
    )

    async def resolve(
        self, *, backend: str, amqp_url: str | None, probe: Callable[[], Awaitable[str | None]]
    ) -> tuple[str, str | None]:
        """The backend to use, and the line that says why when `auto` fell back to `local`.
        `probe` answers why the broker cannot be used, or None when it can."""
        configured = bool(amqp_url and amqp_url.strip())
        if backend == "local":
            return "local", None
        if backend == "rabbitmq":
            if not configured:
                raise TestHarnessNotConfigured(self.NOT_CONFIGURED)
            return "rabbitmq", None
        if backend == "auto":
            if not configured:
                return "local", "backend=local (auto: no [bus] amqp_url is configured)"
            reason = await probe()
            if reason is None:
                return "rabbitmq", None
            return "local", f"backend=local (auto: {reason})"
        raise ValueError(f"test-harness backend must be auto, local or rabbitmq; got {backend!r}")
