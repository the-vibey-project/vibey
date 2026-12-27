# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.cli.engine.services.interfaces.local_doctor_probe_interface import (
        LocalDoctorProbeInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.ollama_residency_interface import (
        OllamaResidencyInterface,
    )


@runtime_checkable
class LocalDoctorProbesInterface(Protocol):
    """Builds doctor's local sections, in the order `vibey doctor` prints them."""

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
        llm_tooling: Callable[[], tuple[list[str], bool]] | None = ...,
        web_search: Callable[[], tuple[list[str], bool]] | None = ...,
        run_inputs: Callable[[], tuple[list[str], bool]] | None = ...,
        isolation: Callable[[], tuple[list[str], bool]] | None = ...,
        eternity: Callable[[], tuple[list[str], bool]] | None = ...,
        ollama_residency: OllamaResidencyInterface | None = ...,
        loop_bus: Callable[[], Awaitable[tuple[list[str], bool]]] | None = ...,
    ) -> tuple[LocalDoctorProbeInterface, ...]:
        """The sections `vibey doctor` runs, from the printing helpers it names; the loop-bus
        section first when `loop_bus` is given; the run-inputs
        section after host health when `run_inputs` is given, the web-search section after it
        when `web_search` is given, and the LLM tooling section last, when `llm_tooling` is
        given."""
        ...

    def for_editor(self) -> tuple[LocalDoctorProbeInterface, ...]:
        """The same sections for `vibey acp`: nothing printed, the database read as lines, the
        web-search section, and the LLM tooling section last."""
        ...
