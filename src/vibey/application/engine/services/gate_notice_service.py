# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping

from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.application.engine.models.gate_notices import GateNotices
from vibey.application.engine.services.interfaces.gate_notice_service_interface import (
    GateNoticeServiceInterface,
)
from vibey.application.engine.services.interfaces.gate_notice_store_interface import (
    GateNoticeStoreInterface,
)
from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.application.engine.services.interfaces.notification_sink_interface import (
    NotificationSinkInterface,
)
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.notice_reason import NoticeReason
from vibey.domain.engine.services.gate_notice import GateNotice
from vibey.domain.engine.services.interfaces.notice_channels_interface import (
    NoticeChannelsInterface,
)
from vibey.domain.engine.services.notifications_config import NotificationsConfig


class GateNoticeService(GateNoticeServiceInterface):
    """Sends one notice about one gate and records what became of it."""

    def __init__(
        self,
        *,
        sink: NotificationSinkInterface | None,
        store: GateNoticeStoreInterface | None,
        logger: LoggerInterface,
        channels: NoticeChannelsInterface = GateNotice.notice_channels(),
    ) -> None:
        self._sink = sink
        self._store = store
        self._log = logger
        self._channels = channels

    async def deliver(
        self,
        gate: HumanGateRecord,
        *,
        notice: int,
        config: Mapping[str, object] | None,
        waited_seconds: float = 0.0,
    ) -> GateNotice:
        outcome = await self._send(gate, notice=notice, config=config, waited=waited_seconds)
        await self._record(outcome)
        self._say(outcome)
        return outcome

    async def _send(
        self,
        gate: HumanGateRecord,
        *,
        notice: int,
        config: Mapping[str, object] | None,
        waited: float,
    ) -> GateNotice:
        base = GateNotice(
            project_id=gate.project_id,
            gate_id=gate.gate_id,
            gate_kind=gate.kind,
            job_id=gate.job_id,
            notice=notice,
        )
        try:
            settings = NotificationsConfig.from_data(config or {})
        except ConfigError as exc:
            return self._undeliverable(base, NoticeReason.CONFIG_INVALID, str(exc))
        silence = self._channels.silence(settings)
        if silence is not None:
            return self._undeliverable(base, silence, GateNotices.SILENCE_DETAIL[silence])
        if self._sink is None:
            return self._undeliverable(
                base, NoticeReason.UNWIRED, GateNotices.SILENCE_DETAIL[NoticeReason.UNWIRED]
            )
        kind, title, message = self._wording(gate.kind, notice=notice, waited=waited)
        try:
            result = await self._sink.notify(
                project_id=gate.project_id,
                kind=kind,
                title=title,
                message=message,
                payload={
                    "gate_id": str(gate.gate_id),
                    "gate_kind": gate.kind,
                    "job_id": str(gate.job_id) if gate.job_id is not None else None,
                    "notice": notice,
                },
                config=config,
            )
        except Exception as exc:  # noqa: BLE001 - a notification failure cannot lose a gate
            return self._undeliverable(base, NoticeReason.FAILED, repr(exc))
        failure = self._channels.undelivered(result, settings)
        if failure is not None:
            return self._undeliverable(base, NoticeReason.FAILED, failure, channels=result)
        return GateNotice(
            project_id=base.project_id,
            gate_id=base.gate_id,
            gate_kind=base.gate_kind,
            job_id=base.job_id,
            notice=notice,
            channels=dict(result),
        )

    @staticmethod
    def _undeliverable(
        base: GateNotice,
        reason: NoticeReason,
        detail: str,
        *,
        channels: Mapping[str, object] | None = None,
    ) -> GateNotice:
        return GateNotice(
            project_id=base.project_id,
            gate_id=base.gate_id,
            gate_kind=base.gate_kind,
            job_id=base.job_id,
            notice=base.notice,
            reason=reason,
            detail=detail,
            channels=dict(channels or {}),
        )

    async def _record(self, outcome: GateNotice) -> None:
        """Onto the ledger. A store that fails is said, never raised: the gate stands
        whether or not its notice's record does."""
        if self._store is None:
            return
        try:
            await self._store.record(outcome)
        except Exception as exc:  # noqa: BLE001 - recording cannot lose a gate either
            self._log.warning("gate.notice_unrecorded", **self._fields(outcome), error=repr(exc))

    def _say(self, outcome: GateNotice) -> None:
        if outcome.delivered:
            self._log.info("gate.notified", **self._fields(outcome))
            return
        self._log.warning(
            "gate.notice_undeliverable",
            **self._fields(outcome),
            reason=str(outcome.reason),
            error=outcome.detail,
        )

    def _fields(self, outcome: GateNotice) -> dict[str, object]:
        kind, _, _ = self._wording(outcome.gate_kind, notice=outcome.notice, waited=0.0)
        return {
            "project_id": str(outcome.project_id),
            "gate_id": str(outcome.gate_id),
            "gate_kind": outcome.gate_kind,
            "job_id": str(outcome.job_id) if outcome.job_id is not None else None,
            "notice": outcome.notice,
            "notification_kind": kind,
        }

    @classmethod
    def _wording(cls, gate_kind: str, *, notice: int, waited: float) -> tuple[str, str, str]:
        """The notification's kind, title and message. Gate prompts can carry model and
        tool output, so a notice never quotes one: it is a short, privacy-safe cue."""
        budget = gate_kind == GateNotices.BUDGET_GATE_KIND
        kind = "budget_exceeded" if budget else "human_gate_raised"
        if notice == GateNotice.RAISED_NOTICE:
            title = "Budget Exceeded" if budget else "Human Gate Raised"
            message = (
                "A budget decision is needed to continue."
                if budget
                else "Your response is needed to continue."
            )
            return kind, title, message
        title = "Budget Decision Still Waiting" if budget else "Human Gate Still Waiting"
        needed = "A budget decision" if budget else "Your response"
        return (
            kind,
            title,
            f"{needed} has been needed for {cls._age(waited)}; `vibey gates` lists it "
            f"(reminder {notice}).",
        )

    @staticmethod
    def _age(seconds: float) -> str:
        days = int(seconds // 86_400)
        if days >= 1:
            return f"{days} day{'' if days == 1 else 's'}"
        hours = int(seconds // 3_600)
        if hours >= 1:
            return f"{hours} hour{'' if hours == 1 else 's'}"
        return "under an hour"
