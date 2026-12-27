# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `GateNoticesSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.cli.engine.services.interfaces.gate_notice_doctor_interface import (
        GateNoticeDoctorInterface,
    )
    from vibey.cli.engine.services.interfaces.gate_readers_opener_interface import (
        GateReadersOpenerInterface,
    )
    from vibey.cli.engine.services.interfaces.gate_reminders_command_interface import (
        GateRemindersCommandInterface,
    )
    from vibey.cli.engine.services.interfaces.gate_reminders_presenter_interface import (
        GateRemindersPresenterInterface,
    )


@runtime_checkable
class GateNoticesSupportInterface(Protocol):
    @classmethod
    def gate_reminders_presenter(cls) -> GateRemindersPresenterInterface: ...

    @classmethod
    def gate_reminders(cls) -> GateRemindersCommandInterface: ...

    @classmethod
    def gate_readers(cls) -> GateReadersOpenerInterface: ...

    @classmethod
    def gate_notice_doctor(cls) -> GateNoticeDoctorInterface: ...
