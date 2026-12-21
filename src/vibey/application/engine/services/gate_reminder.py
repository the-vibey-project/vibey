# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections import defaultdict
from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from vibey.application.engine.contracts.gate_reminder_report import GateReminderReport
from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.application.engine.contracts.planned_notice import PlannedNotice
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.gate_notice_service_interface import (
    GateNoticeServiceInterface,
)
from vibey.application.engine.services.interfaces.gate_notice_store_interface import (
    GateNoticeStoreInterface,
)
from vibey.application.engine.services.interfaces.gate_reminder_interface import (
    GateReminderInterface,
)
from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
)
from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.application.engine.services.interfaces.project_reader_interface import (
    ProjectReaderInterface,
)
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.services.gate_notice import GateNotice
from vibey.domain.engine.services.interfaces.notice_channels_interface import (
    NoticeChannelsInterface,
)
from vibey.domain.engine.services.interfaces.reminder_schedule_interface import (
    ReminderScheduleInterface,
)
from vibey.domain.engine.services.notifications_config import NotificationsConfig
from vibey.domain.engine.services.reminder_schedule import ReminderSchedule


class GateReminder(GateReminderInterface):
    """Sweeps open gates and sends each the notice now due on its project's schedule."""

    def __init__(
        self,
        *,
        gates: HumanGateRepositoryInterface,
        projects: ProjectReaderInterface,
        store: GateNoticeStoreInterface,
        notices: GateNoticeServiceInterface,
        clock: ClockInterface,
        logger: LoggerInterface,
        interval_seconds: int = GateNotice.DEFAULT_SWEEP_INTERVAL_SECONDS,
        channels: NoticeChannelsInterface = GateNotice.notice_channels(),
    ) -> None:
        self._gates = gates
        self._projects = projects
        self._store = store
        self._notices = notices
        self._clock = clock
        self._log = logger
        self._interval = interval_seconds
        self._channels = channels
        # Keyed by the sweep's scope: a project, or None for every project.
        self._last: dict[UUID | None, datetime] = {}

    async def run_if_due(self, project_id: UUID | None) -> GateReminderReport | None:
        now = self._clock.now()
        last = self._last.get(project_id)
        if last is not None and (now - last).total_seconds() < self._interval:
            return None
        # Claimed before the first await, so parallel drive loops sharing this sweep
        # cannot both find it due.
        self._last[project_id] = now
        return await self.run(project_id)

    async def run(
        self, project_id: UUID | None = None, *, dry_run: bool = False
    ) -> GateReminderReport:
        now = self._clock.now()
        try:
            gates, projects = await self._read(project_id)
        except Exception as exc:
            report = GateReminderReport(
                project_id=project_id, dry_run=dry_run, unreadable=(f"open gates: {exc}",)
            )
            self._log_report(report)
            return report
        named = {project.project_id: project for project in projects}
        grouped: dict[UUID, list[HumanGateRecord]] = defaultdict(list)
        for gate in gates:
            # A gate whose project was deleted between the two reads went with it.
            if gate.project_id in named:
                grouped[gate.project_id].append(gate)
        sent: list[GateNotice] = []
        planned: list[PlannedNotice] = []
        unreadable: list[str] = []
        for pid, waiting in grouped.items():
            project = named[pid]
            try:
                recorded = await self._store.recorded(pid)
            except Exception as exc:
                # 10.g: an unreadable record is reported, and nothing is sent on a guess.
                unreadable.append(f"project {project.name}: notices on record: {exc}")
                continue
            schedule, silent = self._schedule(project)
            for gate in waiting:
                waited = max((now - gate.raised_at).total_seconds(), 0.0)
                due = schedule.due(
                    waited_seconds=waited,
                    recorded=recorded.get(gate.gate_id, frozenset()),
                    silent=silent,
                )
                if due is None:
                    continue
                if dry_run:
                    planned.append(
                        PlannedNotice(
                            project_id=pid,
                            gate_id=gate.gate_id,
                            gate_kind=gate.kind,
                            notice=due,
                            waited_seconds=waited,
                        )
                    )
                    continue
                sent.append(
                    await self._notices.deliver(
                        gate, notice=due, config=project.config, waited_seconds=waited
                    )
                )
        report = GateReminderReport(
            project_id=project_id,
            dry_run=dry_run,
            waiting=sum(len(waiting) for waiting in grouped.values()),
            sent=tuple(sent),
            planned=tuple(planned),
            unreadable=tuple(unreadable),
        )
        self._log_report(report)
        return report

    async def _read(
        self, project_id: UUID | None
    ) -> tuple[Sequence[HumanGateRecord], Sequence[ProjectRecord]]:
        if project_id is None:
            # Gates first: a gate never outlives its project, so every project a gate
            # read here names is still there to be read next.
            return await self._gates.open_all(), await self._projects.list_all()
        gates = await self._gates.open_for_project(project_id)
        project = await self._projects.get(project_id)
        return gates, (project,) if project is not None else ()

    def _schedule(self, project: ProjectRecord) -> tuple[ReminderScheduleInterface, bool]:
        """The project's schedule, and whether nobody can hear it. A configuration that
        does not parse is silent: its raise notice says so (`config_invalid`)."""
        try:
            settings = NotificationsConfig.from_data(project.config)
        except ConfigError:
            return ReminderSchedule(), True
        return settings.reminders(), self._channels.silence(settings) is not None

    def _log_report(self, report: GateReminderReport) -> None:
        scope = str(report.project_id) if report.project_id is not None else "all"
        for source in report.unreadable:
            self._log.warning("gate.remind_unreadable", project_id=scope, source=source)
        if report.planned:
            self._log.info("gate.reminders_planned", project_id=scope, planned=len(report.planned))
