# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One adapter that lets a local-service class join the install stack.

`PostgresLocalService` keeps its own initdb, role and version rules: behaviour a catalogue
cannot express. This adapts the `status()` and `install()` it already has to the stack's
`DependencyInstaller` port, so the next such class (RabbitMQ) needs no copy (10.e).
"""

from vibey.domain.engine.models.dependency_report import DependencyReport
from vibey.domain.engine.models.dependency_state import DependencyState
from vibey.infrastructure.engine.services.interfaces.local_service_installer_interface import (
    LocalServiceInstallerInterface,
)
from vibey.infrastructure.engine.services.interfaces.local_service_like_interface import (
    LocalServiceLikeInterface,
)


class LocalServiceInstaller(LocalServiceInstallerInterface):
    def __init__(self, key: str, title: str, service: LocalServiceLikeInterface) -> None:
        self.key = key
        self.title = title
        self._service = service

    def check(self) -> DependencyReport:
        status = self._service.status()
        if status.ready:
            return DependencyReport(self.key, DependencyState.READY, status.detail)
        state = DependencyState.STOPPED if status.installed else DependencyState.MISSING
        return DependencyReport(self.key, state, status.detail, fix=self._fix())

    def install(self) -> DependencyReport:
        result = self._service.install()
        state = DependencyState.READY if result.ok else DependencyState.FAILED
        fix = "" if result.ok else self._fix()
        return DependencyReport(self.key, state, result.detail, changed=result.changed, fix=fix)

    def _fix(self) -> str:
        return f"vibey install --only {self.key}"
