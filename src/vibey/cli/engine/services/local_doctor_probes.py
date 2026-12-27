# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import os
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import TYPE_CHECKING

from vibey.cli.engine.services.gate_notices_support import GateNoticesSupport
from vibey.cli.engine.services.host_health_doctor import HostHealthDoctor
from vibey.cli.engine.services.interfaces.local_doctor_probe_interface import (
    LocalDoctorProbeInterface,
)
from vibey.cli.engine.services.interfaces.local_doctor_probes_interface import (
    LocalDoctorProbesInterface,
)
from vibey.cli.engine.services.isolation_doctor import IsolationDoctor
from vibey.cli.engine.services.llm_tooling_section import LlmToolingSection
from vibey.cli.engine.services.loop_bus_doctor import LoopBusDoctor
from vibey.cli.engine.services.run_inputs_doctor import RunInputsDoctor
from vibey.cli.engine.services.sabbath import Sabbath
from vibey.cli.engine.services.serve import Serve
from vibey.cli.engine.services.supervisor_command import SupervisorCommand
from vibey.cli.engine.services.web_search_doctor import WebSearchDoctor
from vibey.infrastructure.engine.services.local_engine_settings import LocalEngineSettings
from vibey.infrastructure.engine.services.ollama_residency import OllamaResidency

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.interfaces.ollama_residency_interface import (
        OllamaResidencyInterface,
    )

    pass
    from vibey.cli.engine.services.section_probe import SectionProbe


class LocalDoctorProbes(LocalDoctorProbesInterface):
    """Declared by `interfaces/doctor_probes_interface.py::LocalDoctorProbesInterface`."""

    def for_doctor(
        self,
        *,
        database_security: Callable[[], Awaitable[bool]],
        passwordless_reach: Callable[[], Awaitable[bool]],
        hub_exposure: Callable[[], bool],
        sabbath: Callable[[], tuple[list[str], bool]],
        gate_notices: Callable[[], Awaitable[str]],
        supervisor: Callable[[], tuple[list[str], bool]],
        host_health: Callable[[], tuple[list[str], bool]],
        ollama_enabled: Callable[[], bool],
        llm_tooling: Callable[[], tuple[list[str], bool]] | None = None,
        web_search: Callable[[], tuple[list[str], bool]] | None = None,
        run_inputs: Callable[[], tuple[list[str], bool]] | None = None,
        isolation: Callable[[], tuple[list[str], bool]] | None = None,
        eternity: Callable[[], tuple[list[str], bool]] | None = None,
        ollama_residency: OllamaResidencyInterface | None = None,
        loop_bus: Callable[[], Awaitable[tuple[list[str], bool]]] | None = None,
    ) -> tuple[LocalDoctorProbeInterface, ...]:
        from vibey.cli.engine.services.doctor_probes import DoctorProbes
        from vibey.cli.engine.services.section_probe import SectionProbe

        return (
            *(
                ()
                if loop_bus is None
                else (SectionProbe.listed_async(DoctorProbes.LOOP_BUS, loop_bus),)
            ),
            SectionProbe.printed("database-security", database_security),
            SectionProbe.printed("db-passwordless", passwordless_reach),
            *self._rest(
                hub_exposure=SectionProbe.printed_sync("hub-exposure", hub_exposure),
                sabbath=sabbath,
                gate_notices=gate_notices,
                supervisor=supervisor,
                host_health=host_health,
                ollama_enabled=ollama_enabled,
                ollama_residency=ollama_residency,
            ),
            *(() if eternity is None else (SectionProbe.listed("eternity", eternity),)),
            *(
                ()
                if run_inputs is None
                else (SectionProbe.listed(DoctorProbes.RUN_INPUTS, run_inputs),)
            ),
            *(
                ()
                if web_search is None
                else (SectionProbe.listed(DoctorProbes.WEB_SEARCH, web_search),)
            ),
            *(
                ()
                if isolation is None
                else (SectionProbe.listed(DoctorProbes.ISOLATION, isolation),)
            ),
            *(
                ()
                if llm_tooling is None
                else (SectionProbe.listed(DoctorProbes.LLM_TOOLING, llm_tooling),)
            ),
        )

    def for_editor(self) -> tuple[LocalDoctorProbeInterface, ...]:
        from vibey.cli.engine.services.doctor_probes import DoctorProbes
        from vibey.cli.engine.services.section_probe import SectionProbe

        return (
            SectionProbe.listed_async(
                DoctorProbes.LOOP_BUS, LoopBusDoctor.loop_bus_doctor().doctor_lines
            ),
            SectionProbe.listed_async(
                "database-security", DoctorProbes.local_database_doctor().security_lines
            ),
            SectionProbe.listed_async(
                "db-passwordless", DoctorProbes.local_database_doctor().passwordless_lines
            ),
            *self._rest(
                hub_exposure=SectionProbe.listed(
                    "hub-exposure", Serve.serve_instance().exposure_lines
                ),
                sabbath=Sabbath.sabbath().doctor_lines,
                gate_notices=GateNoticesSupport.gate_notice_doctor().line,
                supervisor=SupervisorCommand.supervisor().doctor_lines,
                host_health=HostHealthDoctor.host_health().doctor_lines,
                ollama_enabled=self._local_engine_on,
            ),
            SectionProbe.listed(
                DoctorProbes.RUN_INPUTS, RunInputsDoctor.run_inputs_doctor().doctor_lines
            ),
            SectionProbe.listed(
                DoctorProbes.WEB_SEARCH, WebSearchDoctor.web_search_doctor().doctor_lines
            ),
            SectionProbe.listed(
                DoctorProbes.ISOLATION, IsolationDoctor.isolation_doctor().doctor_lines
            ),
            SectionProbe.listed(
                DoctorProbes.LLM_TOOLING, LlmToolingSection.llm_tooling_section().doctor_lines
            ),
        )

    @staticmethod
    def _rest(
        *,
        hub_exposure: SectionProbe,
        sabbath: Callable[[], tuple[list[str], bool]],
        gate_notices: Callable[[], Awaitable[str]],
        supervisor: Callable[[], tuple[list[str], bool]],
        host_health: Callable[[], tuple[list[str], bool]],
        ollama_enabled: Callable[[], bool],
        ollama_residency: OllamaResidencyInterface | None = None,
    ) -> tuple[SectionProbe, ...]:
        from vibey.cli.engine.services.doctor_probes import DoctorProbes
        from vibey.cli.engine.services.section_probe import SectionProbe

        async def residency() -> str:
            # Built when it runs, so whatever stands under the name then is what runs.
            return await (ollama_residency or OllamaResidency()).line(os.environ)

        return (
            hub_exposure,
            SectionProbe.single("ollama", residency, when=ollama_enabled),
            SectionProbe.listed("sabbath", sabbath, prefix=DoctorProbes.SABBATH_PREFIX),
            SectionProbe.single("gate-notices", gate_notices),
            SectionProbe.listed("supervisor", supervisor),
            SectionProbe.listed("host-health", host_health),
        )

    @staticmethod
    def _local_engine_on() -> bool:
        """Whether any local engine is switched on, read as `vibey doctor` reads it: the
        folder's `vibey.toml` under the environment. Only then is the Ollama line said."""
        return LocalEngineSettings.from_toml(
            Path.cwd() / "vibey.toml", environ=os.environ
        ).any_enabled
