# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Final

from vibey.application.engine.contracts.dto import DoctorMark

if TYPE_CHECKING:
    import asyncpg

    from vibey.cli.engine.services.interfaces.local_doctor_probe_interface import (
        LocalDoctorProbeInterface,
    )
    from vibey.cli.engine.services.local_doctor_probes import LocalDoctorProbes
    from vibey.infrastructure.engine.models.cluster_check import ClusterCheck
from vibey.cli.engine.services.interfaces.doctor_probes_interface import DoctorProbesInterface
from vibey.cli.engine.services.local_database_doctor import LocalDatabaseDoctor

type Gather = Callable[[], Awaitable[tuple[tuple[str, ...], bool]]]
type Connect = Callable[[str], Awaitable[tuple[ClusterCheck, asyncpg.Connection | None]]]


class DoctorProbes(DoctorProbesInterface):
    """`vibey doctor`'s local sections as doctor probes, for `vibey doctor` and `vibey acp` (SP-ACP).

    The sections were written to print: the database's two sections and the hub-exposure line echo
    `MARK name detail` lines, and the sabbath, supervisor and host-health sections return theirs.
    `vibey acp`'s bootstrap needs the same checks as data, and must never let one write to stdout --
    there, stdout is the protocol stream. So each section is wrapped as a `SectionProbe`:

    - A section that **prints** runs with stdout redirected into a buffer (`contextlib.
      redirect_stdout`); a synchronous one runs on a worker thread, so a slow check never holds the
      event loop, and one printing capture at a time is allowed (`redirect_stdout` swaps the
      process's `sys.stdout`). Only `vibey doctor` captures: the editor's set reads every section
      as lines (`LocalDatabaseDoctor`'s line forms, `exposure_lines`), so under `vibey acp` nothing
      swaps `sys.stdout` at all.
    - What a section printed or returned is read back line by line, in the grammar
      `doctor_output.DoctorLineParser` already reads for `--json`: `MARK name detail`, the Ollama
      line's `name MARK: detail` (`OK` as `PASS`, `SKIP` as `UNKNOWN`), the sabbath's
      `sabbath  <what>` lines, and an indented line continuing the finding before it. A line in no
      grammar is kept as `UNKNOWN`, never dropped.
    - A result always agrees with the section's own verdict: a section that failed without a `FAIL`
      line has its last finding (or an added one) marked `FAIL`, and one that passed has no `FAIL`.
      So `DoctorChecks.passed` is exactly what `vibey doctor` decided before.
    - Every result keeps the exact lines it came from, and `show` prints them through doctor's
      output the way the section's own call did (`captured_sync` for a printed section, `lines`
      for one that returned lines), so `vibey doctor` and `vibey doctor --json` stay byte for byte
      what they were.

    `LOCAL_DOCTOR_PROBES` is the editor's set: the same sections in the order `vibey doctor` prints
    them, each read as lines (no capture, and none across an await).
    `vibey doctor` builds its own set from the printing helpers it names, through `for_doctor`, so
    whatever stands under those names when it runs is what runs. The two database sections moved
    here from `cli/main.py` (`LocalDatabaseDoctor`); `main.py` keeps their old names.

    Declared by `interfaces/doctor_probes_interface.py`.
    """

    """Run a section: the lines it printed or returned, and whether it passed."""

    MARKS: Final[frozenset[str]] = frozenset({"PASS", "WARN", "FAIL", "UNKNOWN"})

    NAMED_MARKS: Final[dict[str, DoctorMark]] = {"OK": "PASS", "WARN": "WARN", "SKIP": "UNKNOWN"}

    """The Ollama line's marks, as a doctor result's."""

    SABBATH_PREFIX: Final = "sabbath"

    LLM_TOOLING: Final = "llm-tooling"

    """The section that reports each detected client's LLM-facing surfaces (`cli/llm_tooling.py`);
it never fails doctor."""

    LOOP_BUS: Final = "loop-bus"
    RUN_INPUTS: Final = "run-inputs"

    """The section that names the run input store `[inputs]` puts in force, the config file it came
from, and whether it answers (`cli/run_inputs_doctor.py`; SP-LOOPS Phase 3c, ADR-0105)."""

    WEB_SEARCH: Final = "web-search"

    ISOLATION: Final = "isolation"

    """The section that reports whether the local SearXNG answers and whether a Brave backup is
configured (`cli/web_search_doctor.py`); a SearXNG that is down is a WARN, never a FAIL."""

    @classmethod
    @functools.cache
    def local_database_doctor(cls) -> LocalDatabaseDoctor:
        return LocalDatabaseDoctor()

    @classmethod
    @functools.cache
    def local_doctor(cls) -> LocalDoctorProbes:
        from vibey.cli.engine.services.local_doctor_probes import LocalDoctorProbes

        return LocalDoctorProbes()

    @classmethod
    @functools.cache
    def local_doctor_probes(cls) -> tuple[LocalDoctorProbeInterface, ...]:
        return DoctorProbes.local_doctor().for_editor()

    """Doctor's local sections as `vibey acp`'s bootstrap runs them, in `vibey doctor`'s order;
`bootstrap.build_acp_agent` wraps them in its own `DoctorChecks`."""
