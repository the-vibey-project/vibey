# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DoctorProbes` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.cli.engine.services.interfaces.local_database_doctor_interface import (
        LocalDatabaseDoctorInterface,
    )
    from vibey.cli.engine.services.interfaces.local_doctor_probe_interface import (
        LocalDoctorProbeInterface,
    )
    from vibey.cli.engine.services.interfaces.local_doctor_probes_interface import (
        LocalDoctorProbesInterface,
    )


@runtime_checkable
class DoctorProbesInterface(Protocol):
    @classmethod
    def local_database_doctor(cls) -> LocalDatabaseDoctorInterface: ...

    @classmethod
    def local_doctor(cls) -> LocalDoctorProbesInterface: ...

    @classmethod
    def local_doctor_probes(cls) -> tuple[LocalDoctorProbeInterface, ...]: ...
