# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import os
from collections import Counter
from collections.abc import Callable
from uuid import UUID

from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.cli.engine.services.interfaces.gate_notice_doctor_interface import (
    GateNoticeDoctorInterface,
)
from vibey.cli.engine.services.interfaces.gate_readers_opener_interface import (
    GateReadersOpenerInterface,
)
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.notice_reason import NoticeReason
from vibey.domain.engine.services.gate_notice import GateNotice
from vibey.domain.engine.services.interfaces.notice_channels_interface import (
    NoticeChannelsInterface,
)
from vibey.domain.engine.services.notifications_config import NotificationsConfig


class GateNoticeDoctor(GateNoticeDoctorInterface):
    """`vibey doctor`'s gate-notices line: how many open gates nobody will be told about."""

    def __init__(
        self,
        *,
        readers: GateReadersOpenerInterface | None = None,
        channels: NoticeChannelsInterface = GateNotice.notice_channels(),
        environ: Callable[[], dict[str, str]] = lambda: dict(os.environ),
    ) -> None:
        from vibey.cli.engine.services.gate_notices_support import GateNoticesSupport

        if readers is None:
            readers = GateNoticesSupport.gate_readers()
        self._readers = readers
        self._channels = channels
        self._environ = environ

    async def line(self) -> str:
        from vibey.cli.engine.services.gate_notices_support import GateNoticesSupport

        dsn = self._environ().get("VIBEY_PG_URL", "").strip()
        if not dsn:
            return f"UNKNOWN {GateNoticesSupport.CHECK_NAME:<20} VIBEY_PG_URL is not set; no gates to count"
        try:
            async with self._readers.open(dsn) as readers:
                gates = await readers.gates.open_all()
                projects = await readers.projects.list_all()
        except Exception as exc:
            return (
                f"UNKNOWN {GateNoticesSupport.CHECK_NAME:<20} could not read the open gates: {exc}"
            )
        names = {project.project_id: project.name for project in projects}
        waiting = [gate for gate in gates if gate.project_id in names]
        if not waiting:
            return f"PASS {GateNoticesSupport.CHECK_NAME:<20} no open gates"
        reasons: dict[UUID, NoticeReason] = {}
        for project in projects:
            reason = self._silence(project)
            if reason is not None:
                reasons[project.project_id] = reason
        silent = Counter(gate.project_id for gate in waiting if gate.project_id in reasons)
        total = len(waiting)
        if not silent:
            return (
                f"PASS {GateNoticesSupport.CHECK_NAME:<20} {total} gate{'' if total == 1 else 's'} waiting; "
                "every one's project has a notification channel"
            )
        count = sum(silent.values())
        told = total - count
        where = ", ".join(
            f"{names[pid]} {n} ({GateNoticesSupport.REASON_WORDS[reasons[pid]]})"
            for pid, n in sorted(silent.items(), key=lambda item: names[item[0]])
        )
        rest = f"; {told} more will be" if told else ""
        return (
            f"WARN {GateNoticesSupport.CHECK_NAME:<20} {count} gate{'' if count == 1 else 's'} waiting, "
            f"nobody will be told{rest}: {where}. Set [notifications] enabled = true with "
            "a webhook, messaging, email or SMS channel, or watch `vibey gates`"
        )

    def _silence(self, project: ProjectRecord) -> NoticeReason | None:
        try:
            return self._channels.silence(NotificationsConfig.from_data(project.config))
        except ConfigError:
            return NoticeReason.CONFIG_INVALID
