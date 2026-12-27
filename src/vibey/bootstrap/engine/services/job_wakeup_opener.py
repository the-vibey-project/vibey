# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Callable

from vibey.application.engine.services.interfaces.job_ready_notifier_interface import (
    JobReadyNotifierInterface,
)
from vibey.bootstrap.engine.services.interfaces.connecting_job_ready_notifier_interface import (
    ConnectingJobReadyNotifierInterface,
)
from vibey.bootstrap.engine.services.interfaces.job_wakeup_opener_interface import (
    JobWakeupOpenerInterface,
)


class JobWakeupOpener(JobWakeupOpenerInterface):
    def __init__(
        self,
        dsn: str,
        *,
        notifier_factory: Callable[[str], ConnectingJobReadyNotifierInterface] | None = None,
    ) -> None:
        self._dsn = dsn
        self._notifier_factory = notifier_factory

    async def open(self) -> JobReadyNotifierInterface:
        if self._notifier_factory is not None:
            notifier = self._notifier_factory(self._dsn)
        else:
            notifier = self._default_notifier(self._dsn)
        await notifier.connect()
        return notifier

    async def close(self, notifier: JobReadyNotifierInterface) -> None:
        close = getattr(notifier, "close", None)
        if callable(close):
            await close()

    def _default_notifier(self, dsn: str) -> ConnectingJobReadyNotifierInterface:
        """Transitional: resolved at call time only so the CLI tests that still patch this
        class keep working until `fakes-job-wakeup` removes them. New code and tests pass
        `notifier_factory`."""
        from vibey.infrastructure.engine.repositories.postgres_job_ready_notifier import (
            PostgresJobReadyNotifier,
        )

        return PostgresJobReadyNotifier(dsn)
