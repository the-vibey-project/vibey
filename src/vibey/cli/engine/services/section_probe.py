# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import asyncio
import contextlib
import io
import threading
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import replace
from typing import TYPE_CHECKING, ClassVar, cast

import typer

from vibey.application.engine.contracts.doctor_result import DoctorResult
from vibey.application.engine.contracts.dto import DoctorMark
from vibey.cli.engine.services.doctor_line_parser import DoctorLineParser
from vibey.cli.engine.services.interfaces.doctor_output_interface import DoctorOutputInterface

if TYPE_CHECKING:
    pass
from vibey.cli.engine.models.emission import Emission
from vibey.cli.engine.services.interfaces.section_probe_interface import SectionProbeInterface

type Gather = Callable[[], Awaitable[tuple[tuple[str, ...], bool]]]


class SectionProbe(SectionProbeInterface):
    """Declared by `interfaces/doctor_probes_interface.py::LocalDoctorProbeInterface`."""

    _PRINTING: ClassVar[threading.Lock] = threading.Lock()
    """One printing capture at a time: each swaps the process's `sys.stdout`."""

    def __init__(
        self,
        name: str,
        gather: Gather,
        *,
        emission: Emission,
        prefix: str | None = None,
        parser: DoctorLineParser | None = None,
    ) -> None:
        self.name = name
        self._gather = gather
        self._emission = emission
        self._prefix = prefix
        self._parser = parser or DoctorLineParser()

    @classmethod
    def printed(cls, name: str, section: Callable[[], Awaitable[bool]]) -> SectionProbe:
        """An async section that prints its lines and returns its verdict."""

        async def gather() -> tuple[tuple[str, ...], bool]:
            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                ok = await section()
            return cls._split(buffer.getvalue()), ok

        return cls(name, gather, emission=Emission.PRINTED)

    @classmethod
    def printed_sync(cls, name: str, section: Callable[[], bool]) -> SectionProbe:
        """A synchronous section that prints its lines; run on a worker thread."""

        def capture() -> tuple[tuple[str, ...], bool]:
            buffer = io.StringIO()
            with cls._PRINTING, contextlib.redirect_stdout(buffer):
                ok = section()
            return cls._split(buffer.getvalue()), ok

        async def gather() -> tuple[tuple[str, ...], bool]:
            return await asyncio.to_thread(capture)

        return cls(name, gather, emission=Emission.PRINTED)

    @classmethod
    def listed(
        cls, name: str, section: Callable[[], tuple[list[str], bool]], *, prefix: str | None = None
    ) -> SectionProbe:
        """A synchronous section that returns its lines; run on a worker thread."""

        async def gather() -> tuple[tuple[str, ...], bool]:
            lines, ok = await asyncio.to_thread(section)
            return tuple(lines), ok

        return cls(name, gather, emission=Emission.LINES, prefix=prefix)

    @classmethod
    def listed_async(
        cls, name: str, section: Callable[[], Awaitable[tuple[list[str], bool]]]
    ) -> SectionProbe:
        """An async section that returns its lines."""

        async def gather() -> tuple[tuple[str, ...], bool]:
            lines, ok = await section()
            return tuple(lines), ok

        return cls(name, gather, emission=Emission.LINES)

    @classmethod
    def single(
        cls,
        name: str,
        line: Callable[[], Awaitable[str]],
        *,
        when: Callable[[], bool] = lambda: True,
    ) -> SectionProbe:
        """An async section that returns one line and never fails doctor (doctor `say`s it);
        `when` false (read on a worker thread) runs nothing and says nothing."""

        async def gather() -> tuple[tuple[str, ...], bool]:
            if not await asyncio.to_thread(when):
                return (), True
            return (await line(),), True

        return cls(name, gather, emission=Emission.LINES)

    async def run(self) -> tuple[DoctorResult, ...]:
        lines, ok = await self._gather()
        return self._agreeing(self._read(lines), ok)

    def show(self, out: DoctorOutputInterface, results: Sequence[DoctorResult]) -> None:
        lines = [line for result in results for line in result.lines]
        if not lines:
            return
        if self._emission is Emission.PRINTED:
            out.captured_sync(lambda: self._print(lines))
        else:
            out.lines(lines)

    @staticmethod
    def _print(lines: Sequence[str]) -> bool:
        typer.echo("\n".join(lines))
        return True

    @staticmethod
    def _split(printed: str) -> tuple[str, ...]:
        # On "\n" only, as `typer.echo` wrote them: reprinted joined by "\n", the bytes are the
        # same, and `--json` splits them again exactly as it split the section's own output.
        lines = printed.split("\n")
        if lines[-1] == "":
            lines.pop()
        return tuple(lines)

    def _read(self, lines: Sequence[str]) -> list[DoctorResult]:
        results: list[DoctorResult] = []
        for line in lines:
            if line[:1].isspace() and results:
                before = results[-1]
                more = line.strip()
                detail = f"{before.detail}\n{more}" if before.detail else more
                results[-1] = replace(before, detail=detail, lines=(*before.lines, line))
                continue
            results.append(self._finding(line))
        return results

    def _finding(self, line: str) -> DoctorResult:
        from vibey.cli.engine.services.doctor_probes import DoctorProbes

        found = self._parser.parse(line)
        if found.name is not None and found.mark in DoctorProbes.MARKS:
            return DoctorResult(cast(DoctorMark, found.mark), found.name, found.detail, (line,))
        if found.name is not None and found.mark in DoctorProbes.NAMED_MARKS:
            return DoctorResult(
                DoctorProbes.NAMED_MARKS[found.mark], found.name, found.detail, (line,)
            )
        if self._prefix is not None and line.startswith(f"{self._prefix} "):
            said = line[len(self._prefix) :].strip()
            if said.startswith("FAIL:"):
                return DoctorResult("FAIL", self._prefix, said[len("FAIL:") :].strip(), (line,))
            return DoctorResult("PASS", self._prefix, said, (line,))
        return DoctorResult("UNKNOWN", self.name, line.strip(), (line,))

    def _agreeing(self, results: list[DoctorResult], ok: bool) -> tuple[DoctorResult, ...]:
        """The results, their marks held to the section's own verdict."""
        if ok:
            return tuple(replace(r, mark="WARN") if r.mark == "FAIL" else r for r in results)
        if any(result.mark == "FAIL" for result in results):
            return tuple(results)
        if results:
            return (*results[:-1], replace(results[-1], mark="FAIL"))
        return (DoctorResult("FAIL", self.name, "the check failed without saying why"),)
