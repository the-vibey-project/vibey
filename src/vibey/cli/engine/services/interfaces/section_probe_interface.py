# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SectionProbe` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.doctor_result import DoctorResult
    from vibey.cli.engine.services.interfaces.doctor_output_interface import DoctorOutputInterface


@runtime_checkable
class SectionProbeInterface(Protocol):
    @classmethod
    def printed(cls, name: str, section: Callable[[], Awaitable[bool]]) -> SectionProbeInterface:
        """An async section that prints its lines and returns its verdict."""
        ...

    @classmethod
    def printed_sync(cls, name: str, section: Callable[[], bool]) -> SectionProbeInterface:
        """A synchronous section that prints its lines; run on a worker thread."""
        ...

    @classmethod
    def listed(
        cls, name: str, section: Callable[[], tuple[list[str], bool]], *, prefix: str | None = ...
    ) -> SectionProbeInterface:
        """A synchronous section that returns its lines; run on a worker thread."""
        ...

    @classmethod
    def listed_async(
        cls, name: str, section: Callable[[], Awaitable[tuple[list[str], bool]]]
    ) -> SectionProbeInterface:
        """An async section that returns its lines."""
        ...

    @classmethod
    def single(
        cls, name: str, line: Callable[[], Awaitable[str]], *, when: Callable[[], bool] = ...
    ) -> SectionProbeInterface:
        """An async section that returns one line and never fails doctor (doctor `say`s it); `when` false (read on a worker thread) runs nothing and says nothing."""
        ...

    async def run(self) -> tuple[DoctorResult, ...]: ...

    def show(self, out: DoctorOutputInterface, results: Sequence[DoctorResult]) -> None: ...
