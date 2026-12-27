# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Composes `LoopDoctor` for `vibey doctor` (vibey#892). Nothing here connects: the broker
is dialled by `check()`.

Which loops are checked: paidloop when a paid engine is in `[engines] enabled`, one seat per
such engine; sovereignloop, with its declared models, when a local engine is switched on
(ADR-0107 made it opt-in) or when there is no paid seat to check.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.bootstrap.engine.services.interfaces.loop_doctor_composition_interface import (
    LoopDoctorCompositionInterface,
)
from vibey.bootstrap.engine.services.loop_client_composition import LoopClientComposition
from vibey.bootstrap.engine.services.system_clock import SystemClock
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.domain.engine.services.config import Config
from vibey.domain.engine.services.engine import Engine
from vibey.domain.engine.services.run_protocol_codec import RunProtocolCodec
from vibey.domain.engine.services.run_queue_names import RunQueueNames
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.amqp_client import AmqpClient
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.engine.models.engine_invocation_settings import EngineInvocationSettings
from vibey.infrastructure.engine.models.loop_check import LoopCheck
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.interfaces.loop_doctor_interface import (
    LoopDoctorInterface,
)
from vibey.infrastructure.engine.services.interfaces.user_state_folder_interface import (
    UserStateFolderInterface,
)
from vibey.infrastructure.engine.services.loop_client import LoopClient
from vibey.infrastructure.engine.services.loop_doctor import LoopDoctor
from vibey.infrastructure.engine.services.user_state_folder import UserStateFolder


class LoopDoctorComposition(LoopDoctorCompositionInterface):
    """Declared by `interfaces/loop_doctor_composition_interface.py`."""

    CONNECTION_NAME = "vibey.doctor"
    PROBE_FOLDER = "loop-probe"

    def __init__(
        self,
        *,
        amqp_factory: Callable[[AmqpSettings], AmqpClientInterface] = AmqpClient,
        state_folder: UserStateFolderInterface | None = None,
        clock: ClockInterface | None = None,
    ) -> None:
        self._amqp_factory = amqp_factory
        self._state_folder = state_folder or UserStateFolder()
        self._clock = clock or SystemClock()

    def build(
        self, config: VibeyConfig | None, environ: Mapping[str, str], *, local_enabled: bool
    ) -> LoopDoctorInterface | None:
        settings = EngineInvocationSettings.from_sources(config, environ)
        if not settings.amqp_url:
            return None
        amqp_settings = AmqpSettings(
            LoopClientComposition.broker_url(settings), connection_name=self.CONNECTION_NAME
        )
        amqp = self._amqp_factory(amqp_settings)
        queues = RunQueueNames(prefix=settings.prefix)
        return LoopDoctor(
            amqp=amqp,
            redacted_url=amqp_settings.to_redacted_url(),
            queues=queues,
            client=LoopClient(amqp=amqp, names=queues, codec=RunProtocolCodec(), clock=self._clock),
            loops=self._loops(config, settings, local_enabled),
            probe_cwd=self._probe_cwd(settings.loop_services.root),
        )

    @staticmethod
    def _loops(
        config: VibeyConfig | None, settings: EngineInvocationSettings, local_enabled: bool
    ) -> tuple[LoopCheck, ...]:
        enabled = config.engines.enabled if config is not None else Config.DEFAULT_ENGINES
        paid = {
            d.engine_id.value
            for d in ClaudeloopLocalDescriptors.all_descriptors()
            if Engine.LOOP_BY_TIER[d.tier] is Loop.PAIDLOOP
        }
        paid_seats = tuple(engine for engine in enabled if engine in paid)
        checks: list[LoopCheck] = []
        if local_enabled or not paid_seats:
            loop = Loop.SOVEREIGNLOOP
            models = settings.loop_services.for_loop(loop).effective_models(loop)
            checks.append(LoopCheck(loop_id=loop, seats=models, residency=True))
        if paid_seats:
            checks.append(LoopCheck(loop_id=Loop.PAIDLOOP, seats=paid_seats, residency=False))
        return tuple(checks)

    def _probe_cwd(self, root: str) -> str:
        """A run's working directory must be inside the loop services' root and writable,
        because a seat fences it. The default root `/` is not writable, so the probe then
        uses a folder of vibey's own."""
        if Path(root) != Path("/"):
            return root
        folder = self._state_folder.path() / self.PROBE_FOLDER
        folder.mkdir(parents=True, exist_ok=True)
        return str(folder)
