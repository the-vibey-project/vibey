# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from vibey.application.engine.contracts.conformance_report import ConformanceReport
from vibey.application.engine.contracts.engine_event import EngineEvent
from vibey.application.engine.services.conformance import Conformance
from vibey.domain.engine.models.credits_exhausted import CreditsExhausted
from vibey.domain.engine.models.engine_id import EngineId
from vibey.infrastructure.engine.services.classify_support import ClassifySupport
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.scripted_engine import ScriptedEngine


async def _conformance(adapter: Any, **kwargs: Any) -> ConformanceReport:
    """`run_conformance` with its two bounded waits cut down: the re-tail for a late verdict (default
    10 s) to a tenth of a second, and the poll for the run directory to fill (default 30 s) to one.
    Those defaults are what a real engine gets; against a scripted one that never writes the
    file they are ten and thirty seconds of nothing, per test. A test of a window passes its own."""
    kwargs.setdefault("verdict_poll_seconds", 0.1)
    kwargs.setdefault("run_dir_poll_seconds", 1.0)
    return await Conformance.run_conformance(adapter, **kwargs)


def _fixtures_for(engine_id: EngineId) -> list[tuple[str, dict[str, object], type]]:
    return [("credits", ClassifySupport.CREDITS_FIXTURES[engine_id], CreditsExhausted)]


async def test_scripted_engine_passes_full_conformance(tmp_path: Path) -> None:
    engine = ScriptedEngine(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path)

    report = await _conformance(
        engine, capacity_fixtures=_fixtures_for(ClaudeloopLocalDescriptors.CLAUDELOOP.engine_id)
    )

    assert report.ok, [c for c in report.checks if not c.ok]
    assert {c.name for c in report.checks} == {
        "binary",
        "flags",
        "state_dir",
        "run_dir_shape",
        "snapshot_schema",
        "capacity_map",
        "done_marker",
        "control_plane",
        "structured_verdict",
    }


@pytest.mark.parametrize(
    "descriptor", ClaudeloopLocalDescriptors.all_descriptors(), ids=lambda d: d.engine_id.value
)
async def test_all_four_scripted_descriptors_pass_conformance(descriptor, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    engine = ScriptedEngine(descriptor=descriptor, base_dir=tmp_path)

    report = await _conformance(engine, capacity_fixtures=_fixtures_for(descriptor.engine_id))

    assert report.ok, [c for c in report.checks if not c.ok]


async def test_explicit_trivial_worktree_is_used(tmp_path: Path) -> None:
    """Passing an explicit trivial_worktree covers the False branch at line 38."""
    engine = ScriptedEngine(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path)
    custom_worktree = str(tmp_path / "custom-conformance")

    report = await _conformance(
        engine,
        capacity_fixtures=_fixtures_for(ClaudeloopLocalDescriptors.CLAUDELOOP.engine_id),
        trivial_worktree=custom_worktree,
    )

    assert report.ok, [c for c in report.checks if not c.ok]


async def test_existing_trivial_worktree_refreshes_local_git_identity(tmp_path: Path) -> None:
    engine = ScriptedEngine(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path)
    existing_worktree = tmp_path / "existing-conformance"
    existing_worktree.mkdir()
    subprocess.run(("git", "init", "-q", str(existing_worktree)), check=True)
    subprocess.run(
        ("git", "-C", str(existing_worktree), "config", "user.name", "stale name"),
        check=True,
    )
    subprocess.run(
        ("git", "-C", str(existing_worktree), "config", "user.email", "stale@example.test"),
        check=True,
    )

    report = await _conformance(
        engine,
        capacity_fixtures=_fixtures_for(ClaudeloopLocalDescriptors.CLAUDELOOP.engine_id),
        trivial_worktree=str(existing_worktree),
    )

    assert report.ok, [c for c in report.checks if not c.ok]
    assert (
        subprocess.run(
            ("git", "-C", str(existing_worktree), "config", "--local", "user.name"),
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        == "vibey conformance"
    )
    assert (
        subprocess.run(
            ("git", "-C", str(existing_worktree), "config", "--local", "user.email"),
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        == "vibey-conformance@localhost"
    )


async def test_not_installed_fails_binary_check_without_crashing(tmp_path: Path) -> None:
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path, installed=False
    )

    report = await _conformance(engine)

    assert report.ok is False
    binary_check = next(c for c in report.checks if c.name == "binary")
    assert binary_check.ok is False


async def test_a_deliberately_broken_descriptor_is_detected_not_crashed_on(
    tmp_path: Path,
) -> None:
    """The M3 exit condition, verbatim: a deliberately-broken descriptor is
    detected, not crashed on."""
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP,
        base_dir=tmp_path,
        help_text="--preset low",  # missing most of the claimed flags
    )

    report = await _conformance(engine)

    assert report.ok is False
    flags_check = next(c for c in report.checks if c.name == "flags")
    assert flags_check.ok is False
    assert "--effort" in flags_check.detail


async def test_a_plan_flag_is_a_claimed_flag_the_help_must_show(tmp_path: Path) -> None:
    """A runner that takes its plan as a flag claims that flag like any other. No shipped
    descriptor sets one since ADR-0078, so one is made here: the scripted double's own help
    lists it, and a help text without it fails the check naming it."""
    from dataclasses import replace

    flagged = replace(ClaudeloopLocalDescriptors.CLAUDELOOP, plan_flag="--plan")

    shown = await _conformance(ScriptedEngine(descriptor=flagged, base_dir=tmp_path / "a"))
    assert next(c for c in shown.checks if c.name == "flags").ok is True

    without = ScriptedEngine(
        descriptor=flagged,
        base_dir=tmp_path / "b",
        help_text=ScriptedEngine(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path / "c"
        ).help_text,
    )
    flags = next(c for c in (await _conformance(without)).checks if c.name == "flags")
    assert flags.ok is False
    assert "--plan" in flags.detail


@pytest.mark.parametrize(
    "descriptor",
    [
        ClaudeloopLocalDescriptors.CLAUDELOOP,
        ClaudeloopLocalDescriptors.GPTOSSLOOP,
        ClaudeloopLocalDescriptors.QWENLOOP,
    ],
    ids=lambda d: d.engine_id.value,
)
async def test_capabilities_flag_is_checked_against_help(descriptor, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    """The flag a runner takes its capability document by (SP-LOOPS Phase 4, R1; Phase 5, R3
    and R16 for the local runner) is a claimed flag: a runner whose `run --help` lacks it fails
    the check naming it, before any BUILD run hands it a document it would refuse at argument
    parsing."""
    from dataclasses import replace

    assert descriptor.capabilities_flag == "--capabilities"

    shown = await _conformance(ScriptedEngine(descriptor=descriptor, base_dir=tmp_path / "a"))
    assert next(c for c in shown.checks if c.name == "flags").ok is True

    unflagged = ScriptedEngine(
        descriptor=replace(descriptor, capabilities_flag=None), base_dir=tmp_path / "b"
    )
    without = ScriptedEngine(
        descriptor=descriptor, base_dir=tmp_path / "c", help_text=unflagged.help_text
    )
    flags = next(c for c in (await _conformance(without)).checks if c.name == "flags")
    assert flags.ok is False
    assert "--capabilities" in flags.detail


async def test_wrong_capacity_mapping_is_caught_by_capacity_map_check(tmp_path: Path) -> None:
    engine = ScriptedEngine(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path)
    # Deliberately assert the wrong expected type for a real credits fixture.
    from vibey.domain.engine.models.window_exhausted import WindowExhausted

    bad_fixtures = [
        ("credits", ClassifySupport.CREDITS_FIXTURES[EngineId.CLAUDELOOP], WindowExhausted)
    ]

    report = await _conformance(engine, capacity_fixtures=bad_fixtures)

    capacity_check = next(c for c in report.checks if c.name == "capacity_map")
    assert capacity_check.ok is False


async def test_missing_done_marker_fails_that_check_only(tmp_path: Path) -> None:
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP,
        base_dir=tmp_path,
        script=[
            {"kind": "SessionSeeded", "at": "2026-01-01T00:00:00+00:00", "payload": {}},
        ],
    )

    report = await _conformance(engine)

    done_marker_check = next(c for c in report.checks if c.name == "done_marker")
    assert done_marker_check.ok is False
    # Everything upstream of the missing marker still ran and can still pass.
    run_dir_shape_check = next(c for c in report.checks if c.name == "run_dir_shape")
    assert run_dir_shape_check.ok is True


async def test_adapter_without_help_text_fails_the_flags_check(tmp_path: Path) -> None:
    class _NoHelpTextAdapter(ScriptedEngine):
        pass

    engine = _NoHelpTextAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path)
    del engine.help_text  # slotted dataclass: remove the attribute entirely

    report = await _conformance(engine)

    flags_check = next(c for c in report.checks if c.name == "flags")
    assert flags_check.ok is False
    assert "no help text" in flags_check.detail


async def test_version_below_minimum_fails_the_binary_check(tmp_path: Path) -> None:
    from vibey.application.engine.contracts.preflight_result import PreflightResult

    class _OldVersionAdapter(ScriptedEngine):
        async def preflight(self) -> PreflightResult:
            return PreflightResult(installed=True, version="0.0.1", auth_ok=True)

    engine = _OldVersionAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path)

    report = await _conformance(engine)

    binary_check = next(c for c in report.checks if c.name == "binary")
    assert binary_check.ok is False
    assert "< min" in binary_check.detail


async def test_adapter_start_raising_fails_downstream_checks_without_crashing(
    tmp_path: Path,
) -> None:
    class _BrokenStartAdapter(ScriptedEngine):
        async def start(self, spec):  # type: ignore[no-untyped-def, override]
            raise RuntimeError("disk full")

    engine = _BrokenStartAdapter(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path
    )

    report = await _conformance(engine)

    assert report.ok is False
    for name in ("state_dir", "run_dir_shape", "snapshot_schema", "done_marker"):
        check = next(c for c in report.checks if c.name == name)
        assert check.ok is False
        assert "disk full" in check.detail


async def test_run_dir_shape_waits_for_a_slow_real_engine_instead_of_racing_it(
    tmp_path: Path,
) -> None:
    """A real engine's own startup (SDK client init, first write) can trail
    adapter.start() returning by a beat -- run_conformance must not judge
    run_dir_shape on whatever happened to exist the instant start() returned.
    """
    import asyncio
    import json

    from vibey.application.engine.contracts.run_handle import RunHandle

    class _SlowToWriteAdapter(ScriptedEngine):
        async def start(self, spec):  # type: ignore[no-untyped-def, override]
            run_dir = self.base_dir / self.descriptor.state_dir / "runs" / str(spec.run_id)
            (run_dir / "inbox").mkdir(parents=True, exist_ok=True)
            (run_dir / "snapshots").mkdir(parents=True, exist_ok=True)
            self._handles[spec.run_id] = run_dir

            async def _write_late() -> None:
                await asyncio.sleep(0.05)
                (run_dir / "meta.json").write_text(json.dumps({"run_id": str(spec.run_id)}))
                (run_dir / "events.jsonl").write_text("")
                (run_dir / "snapshots" / "latest.json").write_text(
                    json.dumps({"schema_version": 1, "run_id": str(spec.run_id)})
                )

            asyncio.create_task(_write_late())
            return RunHandle(
                run_id=spec.run_id, engine_id=self.descriptor.engine_id, run_dir=run_dir, pid=None
            )

    engine = _SlowToWriteAdapter(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path
    )

    report = await _conformance(engine)

    check = next(c for c in report.checks if c.name == "run_dir_shape")
    assert check.ok is True, check.detail


async def test_missing_snapshot_fails_snapshot_schema_check(tmp_path: Path) -> None:
    class _NoSnapshotAdapter(ScriptedEngine):
        async def snapshot(self, handle):  # type: ignore[no-untyped-def, override]
            return None

    engine = _NoSnapshotAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path)

    report = await _conformance(engine)

    check = next(c for c in report.checks if c.name == "snapshot_schema")
    assert check.ok is False
    assert check.detail == "no snapshot"


async def test_structured_verdict_claimed_but_missing_fails_that_check(tmp_path: Path) -> None:
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP,
        base_dir=tmp_path,
        script=[
            {
                "kind": "SessionSeeded",
                "at": "2026-01-01T00:00:00+00:00",
                "payload": {"seed_digest": "x"},
            }
        ],
    )

    report = await _conformance(engine, verdict_poll_seconds=0.1)

    check = next(c for c in report.checks if c.name == "structured_verdict")
    assert check.ok is False
    assert "no VerdictRendered" in check.detail


async def test_structured_verdict_not_claimed_is_ok(tmp_path: Path) -> None:
    from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
        ClaudeloopLocalDescriptors,
    )

    # claudeloop-local's descriptor omits STRUCTURED_VERDICT until conformance proves it
    # for the configured local model (§1: "partial").
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.claudeloop_local(), base_dir=tmp_path
    )

    report = await _conformance(engine)

    check = next(c for c in report.checks if c.name == "structured_verdict")
    assert check.ok is True
    assert check.detail == "not claimed"


async def test_a_missing_snapshot_fails_the_run_dir_shape_check(tmp_path: Path) -> None:
    """snapshots/latest.json is what a supervisor reads to learn where a run
    got to, so a run directory without one is not conformant even if every
    other file is present."""

    class _NoSnapshot(ScriptedEngine):
        async def start(self, spec: object) -> object:
            handle = await super().start(spec)  # type: ignore[arg-type]
            (handle.run_dir / "snapshots" / "latest.json").unlink(missing_ok=True)
            return handle

    engine = _NoSnapshot(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP,
        base_dir=tmp_path,
        script=[{"kind": "SessionSeeded", "at": "2026-01-01T00:00:00+00:00", "payload": {}}],
    )

    report = await _conformance(engine, run_dir_poll_seconds=0.05)

    shape = next(c for c in report.checks if c.name == "run_dir_shape")
    assert shape.ok is False
    assert "snapshots/latest.json" in shape.detail


async def test_an_adapter_that_raises_fails_the_control_plane_check_rather_than_the_suite(
    tmp_path: Path,
) -> None:
    """A conformance suite exists to report on adapters, so an adapter that
    throws has to become a failed check, not an exception out of the runner."""

    class _RaisingInbox(ScriptedEngine):
        async def send_prompt(self, handle: object, text: str, *, now: bool) -> None:
            raise RuntimeError("inbox is not writable")

    engine = _RaisingInbox(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP,
        base_dir=tmp_path,
        script=[{"kind": "SessionSeeded", "at": "2026-01-01T00:00:00+00:00", "payload": {}}],
    )

    report = await _conformance(engine)

    control = next(c for c in report.checks if c.name == "control_plane")
    assert control.ok is False
    assert "not writable" in control.detail


async def test_late_verdict_is_found_by_the_bounded_re_tail(tmp_path: Path) -> None:
    """Observed live: the tail can drain in a race with the engine's final
    verdict write, false-failing structured_verdict and marking a healthy
    engine ineligible. The bounded re-tail must catch a verdict that
    appears shortly after the first drain."""
    import json as _json

    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP,
        base_dir=tmp_path,
        script=[
            {
                "kind": "SessionSeeded",
                "at": "2026-01-01T00:00:00+00:00",
                "payload": {"seed_digest": "x"},
            }
        ],
    )

    class _LateVerdict:
        """First drain sees no verdict; the file gains one before the
        re-tail -- the exact race shape from the live flake."""

        def __init__(self) -> None:
            self.drains = 0

        def __getattr__(self, name):  # type: ignore[no-untyped-def]
            return getattr(engine, name)

        async def tail(self, handle):  # type: ignore[no-untyped-def]
            self.drains += 1
            if self.drains == 2:
                with (handle.run_dir / "events.jsonl").open("a") as f:
                    f.write(
                        _json.dumps(
                            {
                                "kind": "VerdictRendered",
                                "at": "2026-01-01T00:00:01+00:00",
                                "payload": {
                                    "complete": True,
                                    "done_marker": ClaudeloopLocalDescriptors.CLAUDELOOP.done_marker,
                                },
                            }
                        )
                        + "\n"
                    )
            async for event in engine.tail(handle):
                yield event

    adapter = _LateVerdict()
    report = await _conformance(adapter, verdict_poll_seconds=5.0)  # type: ignore[arg-type]

    verdict = next(c for c in report.checks if c.name == "structured_verdict")
    assert verdict.ok is True
    marker = next(c for c in report.checks if c.name == "done_marker")
    assert marker.ok is True
    assert adapter.drains >= 2


async def test_terminal_meta_status_is_accepted_as_completion_evidence(tmp_path: Path) -> None:
    """A verdict event is the richer signal but not the only honest
    evidence a run finished: meta.json's terminal status is what tail()
    itself trusts to stop reading. Requiring the event alone once marked a
    fully working engine ineligible for rotation."""
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP,
        base_dir=tmp_path,
        script=[
            {"kind": "SessionSeeded", "at": "2026-01-01T00:00:00+00:00", "payload": {}},
        ],
        meta_status="finished",
    )

    report = await _conformance(engine)

    done_marker_check = next(c for c in report.checks if c.name == "done_marker")
    assert done_marker_check.ok is True
    assert "meta.json" in done_marker_check.detail


async def test_a_non_finished_meta_status_is_not_completion_evidence(tmp_path: Path) -> None:
    """ "failed" and "stopped" are terminal but are not completion."""
    engine = ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP,
        base_dir=tmp_path,
        script=[
            {"kind": "SessionSeeded", "at": "2026-01-01T00:00:00+00:00", "payload": {}},
        ],
        meta_status="failed",
    )

    report = await _conformance(engine)

    done_marker_check = next(c for c in report.checks if c.name == "done_marker")
    assert done_marker_check.ok is False


class _MetaMangling(ScriptedEngine):
    """Scripted engine whose meta.json is missing or unreadable after start —
    the states a crashed or half-written run leaves behind."""

    mode: str = "missing"

    async def start(self, spec):  # type: ignore[no-untyped-def]
        handle = await super().start(spec)
        meta = handle.run_dir / "meta.json"
        if self.mode == "missing":
            meta.unlink()
        else:
            meta.write_text("{not json")
        return handle


async def test_absent_meta_json_leaves_the_done_marker_check_failing(tmp_path: Path) -> None:
    engine = _MetaMangling(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP,
        base_dir=tmp_path,
        script=[{"kind": "SessionSeeded", "at": "2026-01-01T00:00:00+00:00", "payload": {}}],
    )
    engine.mode = "missing"

    report = await _conformance(engine)

    assert next(c for c in report.checks if c.name == "done_marker").ok is False


async def test_unreadable_meta_json_is_treated_as_no_evidence_not_a_crash(tmp_path: Path) -> None:
    """A half-written meta.json must fail the check, never the suite."""
    engine = _MetaMangling(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP,
        base_dir=tmp_path,
        script=[{"kind": "SessionSeeded", "at": "2026-01-01T00:00:00+00:00", "payload": {}}],
    )
    engine.mode = "corrupt"

    report = await _conformance(engine)

    assert next(c for c in report.checks if c.name == "done_marker").ok is False


@pytest.mark.parametrize("from_event", [True, False])
async def test_a_failed_scripted_run_quotes_what_the_engine_said(
    tmp_path: Path, from_event: bool
) -> None:
    """ "no done marker" alone hid a `model_not_found`; the run's own words say what to fix."""

    class _FailingAdapter(ScriptedEngine):
        async def tail(self, handle):  # type: ignore[no-untyped-def, override]
            meta = handle.run_dir / "meta.json"
            meta.write_text('{"status": "failed"}')
            if from_event:
                yield EngineEvent(
                    kind="finished",
                    at=datetime.now(UTC),
                    payload={"success": False, "reason": "model_not_found: claude-x"},
                )

        def diagnostic_tail(self, handle):  # type: ignore[no-untyped-def]
            return "[stderr] model_not_found: claude-x"

    report = await _conformance(
        _FailingAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, base_dir=tmp_path),
        capacity_fixtures=_fixtures_for(EngineId.CLAUDELOOP),
    )

    details = {c.name: c.detail for c in report.checks}
    for name in ("done_marker", "structured_verdict"):
        assert "the run said:" in details[name]
        assert "model_not_found: claude-x" in details[name]
