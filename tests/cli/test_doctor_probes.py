# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`cli/doctor_probes.py`: `vibey doctor`'s local sections as `DoctorProbeInterface`s.

Two promises are held here. A probe never writes to stdout: a section that prints is captured,
so under `vibey acp` nothing reaches the protocol stream. And `vibey doctor` prints, from the
results, exactly the bytes each section printed before, in text and in `--json` (the existing
doctor tests are the end-to-end proof). Module-level test functions rather than a class with an
interface beside it (ADR-0016)."""

from __future__ import annotations

import asyncio
import io
import json
from contextlib import redirect_stdout
from typing import Any

import pytest
import typer

from tests.fakes.database_engines import InMemoryDatabaseEngines
from vibey.application.engine.contracts.doctor_result import DoctorResult
from vibey.application.engine.services.doctor_checks import DoctorChecks
from vibey.application.engine.services.interfaces.doctor_probe_interface import DoctorProbeInterface
from vibey.cli.engine.services.doctor_probes import DoctorProbes
from vibey.cli.engine.services.interfaces.local_database_doctor_interface import (
    LocalDatabaseDoctorInterface,
)
from vibey.cli.engine.services.interfaces.local_doctor_probe_interface import (
    LocalDoctorProbeInterface,
)
from vibey.cli.engine.services.interfaces.local_doctor_probes_interface import (
    LocalDoctorProbesInterface,
)
from vibey.cli.engine.services.json_doctor_output import JsonDoctorOutput
from vibey.cli.engine.services.local_database_doctor import LocalDatabaseDoctor
from vibey.cli.engine.services.section_probe import SectionProbe
from vibey.cli.engine.services.text_doctor_output import TextDoctorOutput
from vibey.infrastructure.engine.models.cluster_check import ClusterCheck
from vibey.infrastructure.engine.models.passwordless_reach_finding import PasswordlessReachFinding
from vibey.infrastructure.engine.models.reach_verdict import ReachVerdict
from vibey.infrastructure.engine.repositories.passwordless_reach_probe import PasswordlessReachProbe
from vibey.infrastructure.engine.services.database_check import DatabaseCheck
from vibey.infrastructure.engine.services.ollama_residency import OllamaResidency


def _quiet_ollama(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    asked: list[int] = []

    async def line(self: OllamaResidency, environ: Any) -> str:
        asked.append(1)
        return "ollama   OK: nothing held"

    monkeypatch.setattr(OllamaResidency, "line", line)
    return asked


async def test_printing_helpers_are_captured_not_leaked(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _quiet_ollama(monkeypatch)
    monkeypatch.delenv("VIBEY_PG_URL", raising=False)

    results = await DoctorChecks(DoctorProbes.local_doctor_probes()).run()

    assert capsys.readouterr().out == ""
    names = {r.name for r in results}
    assert {"hub-exposure", "sabbath", "gate-notices", "ledger-guard", "db-passwordless"} <= names
    assert all(r.mark in {"PASS", "WARN", "FAIL", "UNKNOWN"} for r in results)


def test_the_editor_probes_run_in_doctors_order() -> None:
    assert [p.name for p in DoctorProbes.local_doctor_probes()] == [
        "loop-bus",
        "database-security",
        "db-passwordless",
        "hub-exposure",
        "ollama",
        "sabbath",
        "gate-notices",
        "supervisor",
        "host-health",
        "run-inputs",
        "web-search",
        "isolation",
        "llm-tooling",
    ]


# -- reprinting exactly -------------------------------------------------------------------


async def _printed_ok() -> bool:
    typer.echo("PASS ledger-guard         in force")
    typer.echo("WARN local-auth           trust on the socket\n  set scram-sha-256")
    return True


def _printed_sync() -> bool:
    typer.echo("FAIL hub-exposure         listening on 0.0.0.0 (  odd)")
    return False


def _listed() -> tuple[list[str], bool]:
    return ["sabbath  zone: Europe/Paris", "sabbath  FAIL: no location source answered"], False


async def _one_line() -> str:
    return "WARN gate-notices         2 gates waiting, nobody will be told"


def _probes() -> tuple[SectionProbe, ...]:
    return (
        SectionProbe.printed("database-security", _printed_ok),
        SectionProbe.printed_sync("hub-exposure", _printed_sync),
        SectionProbe.listed("sabbath", _listed, prefix="sabbath"),
        SectionProbe.single("gate-notices", _one_line),
    )


def _old_text() -> str:
    """What doctor printed before: each section straight to stdout."""
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        asyncio.run(_printed_ok())
        _printed_sync()
        for line in _listed()[0]:
            typer.echo(line)
        typer.echo(asyncio.run(_one_line()))
    return buffer.getvalue()


def _old_json() -> list[dict[str, object]]:
    """What `--json` found before: the printed sections captured, the rest as lines."""
    out = JsonDoctorOutput()
    printed = io.StringIO()  # as `JsonDoctorOutput.captured` read an async section
    with redirect_stdout(printed):
        asyncio.run(_printed_ok())
    out.lines(printed.getvalue().splitlines())
    out.captured_sync(_printed_sync)
    out.lines(_listed()[0])
    out.say(asyncio.run(_one_line()))
    return [finding.document() for finding in out._findings]


async def _show(out: Any) -> list[DoctorResult]:
    found: list[DoctorResult] = []
    async for probe, results in DoctorChecks(_probes()).each():
        probe.show(out, results)
        found.extend(results)
    return found


def test_doctor_reprints_every_section_byte_for_byte() -> None:
    expected = _old_text()
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        asyncio.run(_show(TextDoctorOutput()))

    assert buffer.getvalue() == expected


def test_doctor_json_finds_the_same_findings_as_before() -> None:
    out = JsonDoctorOutput()
    asyncio.run(_show(out))

    assert [finding.document() for finding in out._findings] == _old_json()


async def test_results_carry_each_sections_marks_and_lines() -> None:
    found = await DoctorChecks(_probes()).run()

    assert [(r.mark, r.name) for r in found] == [
        ("PASS", "ledger-guard"),
        ("WARN", "local-auth"),
        ("FAIL", "hub-exposure"),
        ("PASS", "sabbath"),
        ("FAIL", "sabbath"),
        ("WARN", "gate-notices"),
    ]
    auth = found[1]
    assert auth.detail == "trust on the socket\nset scram-sha-256"
    assert auth.lines == ("WARN local-auth           trust on the socket", "  set scram-sha-256")
    assert found[3].detail == "zone: Europe/Paris"
    assert found[4].detail == "no location source answered"
    assert not DoctorChecks.passed(found)


# -- a result agrees with its section's own verdict ----------------------------------------


async def test_a_section_that_failed_without_a_fail_line_still_fails() -> None:
    async def quiet_failure() -> bool:
        typer.echo("UNKNOWN ledger-guard      could not tell")
        return False

    async def silent_failure() -> bool:
        return False

    said = await SectionProbe.printed("db", quiet_failure).run()
    unsaid = await SectionProbe.printed("db", silent_failure).run()

    assert [r.mark for r in said] == ["FAIL"]
    assert said[0].lines == ("UNKNOWN ledger-guard      could not tell",)
    assert [(r.mark, r.name, r.lines) for r in unsaid] == [("FAIL", "db", ())]


async def test_a_section_that_passed_never_reads_as_failed() -> None:
    def odd() -> tuple[list[str], bool]:
        return ["FAIL supervisor-worker      stopped"], True

    results = await SectionProbe.listed("supervisor", odd).run()

    assert [r.mark for r in results] == ["WARN"]


async def test_a_line_in_no_grammar_is_kept_as_unknown_and_a_stray_continuation_too() -> None:
    def lines() -> tuple[list[str], bool]:
        return ["  orphan continuation", "free text from a section"], True

    results = await SectionProbe.listed("x", lines).run()

    assert [(r.mark, r.name, r.detail) for r in results] == [
        ("UNKNOWN", "x", "orphan continuation"),
        ("UNKNOWN", "x", "free text from a section"),
    ]


async def test_the_ollama_line_marks_and_its_switch() -> None:
    async def ok() -> str:
        return "ollama   OK: nothing held"

    async def skipped() -> str:
        return "ollama   SKIP: no endpoint"

    async def warned() -> str:
        return "ollama   WARN: holds 32k"

    off_calls: list[int] = []

    async def never() -> str:
        off_calls.append(1)
        return "never"

    assert [(r.mark, r.name) for r in await SectionProbe.single("ollama", ok).run()] == [
        ("PASS", "ollama")
    ]
    assert [r.mark for r in await SectionProbe.single("ollama", skipped).run()] == ["UNKNOWN"]
    assert [r.mark for r in await SectionProbe.single("ollama", warned).run()] == ["WARN"]
    assert await SectionProbe.single("ollama", never, when=lambda: False).run() == ()
    assert off_calls == []


def test_a_probe_that_found_nothing_prints_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    SectionProbe.printed_sync("hub", lambda: True).show(TextDoctorOutput(), ())
    SectionProbe.listed("s", lambda: ([], True)).show(TextDoctorOutput(), ())

    assert capsys.readouterr().out == ""


# -- the database sections, moved here from cli/main.py ------------------------------------


async def test_without_a_dsn_both_database_sections_are_unknown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("VIBEY_PG_URL", raising=False)

    security = await DoctorProbes.local_database_doctor().security_lines()
    reach = await DoctorProbes.local_database_doctor().passwordless_lines()

    assert security == (
        [f"UNKNOWN {'ledger-guard':<20} VIBEY_PG_URL is not set; nothing to check"],
        True,
    )
    assert reach == (
        [f"UNKNOWN {'db-passwordless':<20} VIBEY_PG_URL is not set; nothing to check"],
        True,
    )


async def test_a_database_that_cannot_be_reached_fails_the_security_section(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("VIBEY_PG_URL", "postgresql://nobody@127.0.0.1:1/none")

    lines, ok = await DoctorProbes.local_database_doctor().security_lines()

    assert not ok and lines[0].startswith(f"FAIL {'ledger-guard':<20} cannot connect")


async def test_the_security_section_says_each_check_and_closes_its_connection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _Checks:
        async def run(self, conn: Any, dsn: str) -> tuple[ClusterCheck, ...]:
            return (
                ClusterCheck("ledger-guard", True, "in force"),
                ClusterCheck("local-auth", False, "trusted"),
            )

    server = InMemoryDatabaseEngines()
    monkeypatch.setenv("VIBEY_PG_URL", "postgresql://app@db/x")
    doctor = LocalDatabaseDoctor(database=DatabaseCheck(engines=server), checks=_Checks)

    lines, ok = await doctor.security_lines()

    # The fake server has applied nothing, so every shipped migration is pending.
    assert lines[0].startswith(f"FAIL {'migrations':<20} pending: ")
    assert lines[1:] == [f"PASS {'ledger-guard':<20} in force", f"FAIL {'local-auth':<20} trusted"]
    assert not ok and server.connections[0].closed


@pytest.mark.parametrize(("verdict", "ok"), [(ReachVerdict.FAIL, False), (ReachVerdict.PASS, True)])
async def test_the_reach_section_says_its_verdict(
    monkeypatch: pytest.MonkeyPatch, verdict: ReachVerdict, ok: bool
) -> None:
    async def probe(self: PasswordlessReachProbe, dsn: str) -> PasswordlessReachFinding:
        return PasswordlessReachFinding(verdict, "tried the socket")

    monkeypatch.setattr(PasswordlessReachProbe, "probe", probe)
    monkeypatch.setenv("VIBEY_PG_URL", "postgresql://app@db/x")

    lines, passed = await DoctorProbes.local_database_doctor().passwordless_lines()

    assert lines == [f"{verdict.mark} {'db-passwordless':<20} tried the socket"]
    assert passed is ok


async def test_the_printing_forms_print_what_the_line_forms_return(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("VIBEY_PG_URL", raising=False)

    assert await DoctorProbes.local_database_doctor().security() is True
    assert await DoctorProbes.local_database_doctor().passwordless() is True

    assert capsys.readouterr().out.splitlines() == [
        f"UNKNOWN {'ledger-guard':<20} VIBEY_PG_URL is not set; nothing to check",
        f"UNKNOWN {'db-passwordless':<20} VIBEY_PG_URL is not set; nothing to check",
    ]


async def test_the_editor_reads_whether_a_local_engine_is_on_from_the_folder(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    asked = _quiet_ollama(monkeypatch)
    monkeypatch.chdir(tmp_path)
    ollama = next(p for p in DoctorProbes.local_doctor_probes() if p.name == "ollama")

    monkeypatch.setenv("VIBEY_FEATURE_GPTOSSLOOP", "0")
    monkeypatch.setenv("VIBEY_FEATURE_QWENLOOP", "0")
    monkeypatch.setenv("VIBEY_FEATURE_CLAUDELOOP_LOCAL", "0")
    assert await ollama.run() == ()
    monkeypatch.setenv("VIBEY_FEATURE_GPTOSSLOOP", "1")
    assert [r.mark for r in await ollama.run()] == ["PASS"]
    assert asked == [1]


def test_the_probes_satisfy_their_interfaces() -> None:
    assert isinstance(DoctorProbes.local_doctor(), LocalDoctorProbesInterface)
    assert isinstance(DoctorProbes.local_database_doctor(), LocalDatabaseDoctorInterface)
    for probe in DoctorProbes.local_doctor_probes():
        assert isinstance(probe, LocalDoctorProbeInterface)
        assert isinstance(probe, DoctorProbeInterface)
    assert json.dumps(
        [p.name for p in DoctorProbes.local_doctor_probes()]
    )  # names are plain strings


async def test_output_without_a_final_newline_keeps_its_last_line() -> None:
    import sys

    def unterminated() -> bool:
        sys.stdout.write("PASS hub-exposure  loopback")
        return True

    results = await SectionProbe.printed_sync("hub-exposure", unterminated).run()

    assert [r.lines for r in results] == [("PASS hub-exposure  loopback",)]


def test_the_editor_set_swaps_stdout_for_no_section(monkeypatch: pytest.MonkeyPatch) -> None:
    import contextlib as real

    def never(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("the editor's set redirected sys.stdout")

    monkeypatch.setattr(real, "redirect_stdout", never)
    _quiet_ollama(monkeypatch)
    monkeypatch.delenv("VIBEY_PG_URL", raising=False)

    results = asyncio.run(DoctorChecks(DoctorProbes.local_doctor_probes()).run())

    assert "hub-exposure" in {r.name for r in results}


def test_the_section_is_in_doctor_and_in_the_editor_probes() -> None:
    """`vibey doctor` runs the run-inputs section when it is handed one, right after host
    health; the editor's set always has it (SP-LOOPS Phase 3c, Task 6)."""
    from vibey.cli.engine.services.doctor_probes import DoctorProbes

    async def section() -> bool:
        return True

    def lines() -> tuple[list[str], bool]:
        return [], True

    common = {
        "database_security": section,
        "passwordless_reach": section,
        "hub_exposure": lambda: True,
        "sabbath": lines,
        "gate_notices": lambda: section(),
        "supervisor": lines,
        "host_health": lines,
        "ollama_enabled": lambda: False,
    }
    names = [p.name for p in DoctorProbes.local_doctor().for_doctor(**common, run_inputs=lines)]  # type: ignore[arg-type]
    assert names[names.index("host-health") + 1] == DoctorProbes.RUN_INPUTS == "run-inputs"
    assert DoctorProbes.RUN_INPUTS not in [
        p.name for p in DoctorProbes.local_doctor().for_doctor(**common)
    ]  # type: ignore[arg-type]
    assert DoctorProbes.RUN_INPUTS in [p.name for p in DoctorProbes.local_doctor().for_editor()]


def test_the_eternity_section_is_in_doctor_only_when_given() -> None:
    """#1178: after host health, and only while ETERNITY is on."""
    from vibey.cli.engine.services.doctor_probes import DoctorProbes

    async def section() -> bool:
        return True

    def lines() -> tuple[list[str], bool]:
        return [], True

    common = {
        "database_security": section,
        "passwordless_reach": section,
        "hub_exposure": lambda: True,
        "sabbath": lines,
        "gate_notices": lambda: section(),
        "supervisor": lines,
        "host_health": lines,
        "ollama_enabled": lambda: False,
    }
    probes = DoctorProbes.local_doctor().for_doctor(**common, eternity=lines)  # type: ignore[arg-type]
    names = [p.name for p in probes]
    assert names[names.index("host-health") + 1] == "eternity"
