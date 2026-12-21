# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from uuid import UUID

from vibey.domain.engine.services.interfaces.queue_names_interface import QueueNamesInterface


class QueueNames(QueueNamesInterface):
    """The job exchanges, queues and routing keys under one configurable `[bus] prefix`."""

    def __init__(self, prefix: str = "vibey") -> None:
        self._prefix = prefix

    def jobs_exchange(self) -> str:
        return f"{self._prefix}.jobs"

    def project_queue(self, project_id: UUID) -> str:
        return f"{self._prefix}.jobs.{project_id}"

    def project_key(self, project_id: UUID) -> str:
        return f"job.{project_id}"

    def project_bindings(self, project_id: UUID) -> tuple[str, str]:
        return (f"job.{project_id}", f"*.job.{project_id}")

    def wait_exchange(self) -> str:
        return f"{self._prefix}.jobs.wait"

    def wait_queue(self, tier_seconds: int) -> str:
        return f"{self._prefix}.jobs.wait.w{self._label(tier_seconds)}"

    def wait_key(self, tier_seconds: int, project_id: UUID) -> str:
        return f"w{self._label(tier_seconds)}.job.{project_id}"

    def wait_binding(self, tier_seconds: int) -> str:
        return f"w{self._label(tier_seconds)}.#"

    def dead_exchange(self) -> str:
        return f"{self._prefix}.jobs.dlx"

    def dead_queue(self) -> str:
        return f"{self._prefix}.jobs.dead"

    @staticmethod
    def _label(seconds: int) -> str:
        if seconds < 60:
            return f"{seconds}s"
        if seconds < 3600 and seconds % 60 == 0:
            return f"{seconds // 60}m"
        if seconds % 3600 == 0:
            return f"{seconds // 3600}h"
        return f"{seconds}s"
