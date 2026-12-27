# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey doctor`'s local-stack section (#686).

It only checks. A missing dependency is a WARN naming the command that installs it, never a
FAIL. PostgreSQL is left out: doctor's own line above already reports it.
"""

from __future__ import annotations

import os
from collections.abc import Mapping

from vibey.application.engine.services.interfaces.local_stack_factory_interface import (
    LocalStackFactoryInterface,
)
from vibey.cli.engine.services.interfaces.local_stack_doctor_interface import (
    LocalStackDoctorInterface,
)
from vibey.domain.engine.models.dependency_report import DependencyReport
from vibey.domain.engine.services.local_stack_catalogue import LocalStackCatalogue
from vibey.domain.engine.services.sovereign_model import SovereignModel


class LocalStackDoctor(LocalStackDoctorInterface):
    def __init__(
        self,
        factory: LocalStackFactoryInterface,
        *,
        environ: Mapping[str, str] | None = None,
    ) -> None:
        self._factory = factory
        self._environ = environ

    def lines(self) -> list[str]:
        host = self._factory.host()
        if host is None:
            return [
                f"local stack: {self._factory.host_label()} is not a default OS "
                "(Arch Linux, Fedora, macOS); only PostgreSQL is checked"
            ]
        environ = os.environ if self._environ is None else self._environ
        specs = LocalStackCatalogue().resolve(host, exclude=("postgres",))
        model = SovereignModel.sovereign_catalog().from_environment(environ)
        try:
            installer = self._factory.build(specs, model=model)
        except ValueError as exc:
            return [f"WARN local-stack {exc}"]
        report = installer.check()
        return [self._line(one) for one in report.reports]

    def _line(self, report: DependencyReport) -> str:
        if report.ok:
            return f"PASS stack:{report.key} {report.detail}"
        fix = f" (fix: {report.fix})" if report.fix else ""
        return f"WARN stack:{report.key} {report.detail}{fix}"
