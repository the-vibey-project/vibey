# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Follows one run directory's events until the run is over."""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime
from pathlib import Path

import structlog

from vibey.application.engine.contracts.engine_event import EngineEvent
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.services.engine_descriptor import EngineDescriptor
from vibey.infrastructure.engine.services.events_tail import EventsTail
from vibey.infrastructure.engine.services.interfaces.events_tail_interface import (
    EventsTailInterface,
)
from vibey.infrastructure.engine.services.interfaces.run_dir_tailer_interface import (
    RunDirTailerInterface,
)
from vibey.infrastructure.engine.services.interfaces.worktree_files_interface import (
    WorktreeFilesInterface,
)
from vibey.infrastructure.engine.services.loop_events import LoopEvents


class RunDirTailer(RunDirTailerInterface):
    """The events of a run, translated from its `events.jsonl`."""

    logger = structlog.get_logger(__name__)

    def __init__(
        self,
        descriptor: EngineDescriptor,
        *,
        files: WorktreeFilesInterface,
        events_wait_seconds: float,
        verdict_grace_seconds: float = 5.0,
        events_tail: Callable[..., EventsTailInterface] = EventsTail,
    ) -> None:
        self._descriptor = descriptor
        self._files = files
        self._events_wait_seconds = events_wait_seconds
        self._verdict_grace_seconds = verdict_grace_seconds
        self._events_tail = events_tail

    async def tail(
        self, run_dir: Path, *, run_id: object, exit_code: Callable[[], int | None]
    ) -> AsyncIterator[EngineEvent]:
        events_path = run_dir / "events.jsonl"
        files = self._files

        # Wait for events.jsonl to exist
        events_deadline = time.monotonic() + self._events_wait_seconds
        while files.size(events_path) is None and time.monotonic() < events_deadline:
            await asyncio.sleep(min(0.1, self._events_wait_seconds))
        if files.size(events_path) is None:
            RunDirTailer.logger.warning(
                "events_file_missing",
                run_id=str(run_id),
                path=str(events_path),
            )
            return

        tail = self._events_tail(events_path, opener=lambda: files.open_read(events_path))
        process_exited_without_status_since: float | None = None
        verdict_seen = False
        verdict_deadline: float | None = None
        while True:
            try:
                for event in self._drain(run_id, await asyncio.to_thread(tail.read_new)):
                    verdict_seen = verdict_seen or event.kind == EventKind.VERDICT_RENDERED.value
                    yield event

                # Check if done via meta.json's own status field. Every loop
                # engine's RunMeta documents the same terminal vocabulary
                # (active | stopped | finished | failed) -- none of the four
                # ever write the literal "complete". Checking for that
                # non-existent value meant this loop never broke on its own
                # for any real engine and ran until the read raised (or, if
                # nothing ever raised, forever).
                meta_text = files.read_text(run_dir / "meta.json")
                if meta_text is not None:
                    meta = json.loads(meta_text)
                    if meta.get("status") in ("finished", "failed", "stopped"):
                        # The engine may have appended its last line (normally the
                        # verdict) and written the terminal status after the read at
                        # the top of this poll -- the window includes the consumer's
                        # processing of every event yielded above. Read once more
                        # before flushing, or that line is never seen and the run
                        # reads as "did not report completion".
                        #
                        # The exit code is taken first: a process already gone before
                        # this read can write nothing after it.
                        returncode = exit_code()
                        for event in self._drain(run_id, await asyncio.to_thread(tail.read_new)):
                            verdict_seen = (
                                verdict_seen or event.kind == EventKind.VERDICT_RENDERED.value
                            )
                            yield event

                        # A terminal status is not a verdict: an engine may write its
                        # verdict after it. Keep reading until one arrives, the process
                        # is gone, or the grace period ends.
                        now = asyncio.get_running_loop().time()
                        if verdict_deadline is None:
                            verdict_deadline = now + self._verdict_grace_seconds
                        if not verdict_seen and returncode is None and now < verdict_deadline:
                            await asyncio.sleep(min(0.5, self._verdict_grace_seconds))
                            continue
                        for event in self._drain(run_id, tail.flush()):
                            verdict_seen = (
                                verdict_seen or event.kind == EventKind.VERDICT_RENDERED.value
                            )
                            yield event
                        if not verdict_seen:
                            RunDirTailer.logger.warning(
                                "run_ended_without_verdict",
                                run_id=str(run_id),
                                status=meta.get("status"),
                                returncode=returncode,
                                grace_seconds=self._verdict_grace_seconds,
                            )
                        break

                # A well-behaved engine always writes a terminal status
                # before its process exits. A crash, an early validation
                # failure (confirmed real: codexloop exits immediately with
                # "work plan has no checkbox items" and never touches
                # meta.json's status field), or an unhandled signal means
                # nothing will ever flip that status -- without this check
                # the loop above spins forever, exactly the failure mode its
                # own comment already warned about. Give one extra poll
                # interval after first observing the exit, in case the
                # terminal status write and process exit are racing each
                # other, then give up rather than hang indefinitely.
                returncode = exit_code()
                if returncode is not None:
                    now = asyncio.get_running_loop().time()
                    if process_exited_without_status_since is None:
                        process_exited_without_status_since = now
                    elif now - process_exited_without_status_since > 1.0:
                        RunDirTailer.logger.warning(
                            "process_exited_without_terminal_status",
                            run_id=str(run_id),
                            returncode=returncode,
                        )
                        for event in self._drain(run_id, tail.flush()):
                            yield event
                        break
                else:
                    process_exited_without_status_since = None

                await asyncio.sleep(0.5)  # Poll interval
            except Exception as e:
                RunDirTailer.logger.error(
                    "tail_error",
                    run_id=str(run_id),
                    error=str(e),
                )
                break

    def _drain(self, run_id: object, lines: list[str]) -> list[EngineEvent]:
        """Translate each line, dropping the ones that are skipped."""
        events = (self._translate_line(run_id, line) for line in lines)
        return [event for event in events if event is not None]

    def _translate_line(self, run_id: object, line: str) -> EngineEvent | None:
        """Translate one events.jsonl line, or None when it is skipped.

        A blank, untyped, unknown-type or unparseable line is skipped (the last
        three are logged); a complete line is never retried.
        """
        if not line.strip():
            return None
        try:
            raw = json.loads(line)
            if not isinstance(raw, dict):
                raise ValueError(f"event line is a {type(raw).__name__}, not an object")
            # claudeloop writes {"event_type": ..., "payload": {...}}.
            # codexloop passes the wrapped codex CLI's own stream
            # through nearly verbatim, where the key is "type" and
            # the fields sit at the top level with no payload
            # envelope. Accepting only event_type/kind meant every
            # codexloop event was dropped as "event_missing_type" --
            # its whole entry in LOOP_EVENT_MAP was unreachable, and
            # conformance failures downstream (no verdict, no
            # completion) were really this one parse gap.
            event_type = raw.get("event_type") or raw.get("kind") or raw.get("type")
            if not event_type:
                RunDirTailer.logger.warning(
                    "event_missing_type",
                    run_id=str(run_id),
                    raw=raw,
                )
                return None

            # Translate event_type to EventKind
            kind = LoopEvents.translate_event_type(self._descriptor.engine_id, event_type)
            if kind is None:
                RunDirTailer.logger.info(
                    "unknown_event_type",
                    engine=self._descriptor.engine_id.value,
                    event_type=event_type,
                    detail="skipping gracefully",
                )
                return None

            # Parse timestamp
            at_str = raw.get("at") or raw.get("timestamp") or raw.get("ts")
            at = datetime.fromisoformat(at_str) if at_str else datetime.now(UTC)

            # Enrich payload for verdict events with done_marker.
            # claudeloop's own "finished" event_type covers both
            # success and failure (see application/runner.py),
            # distinguished only by payload["success"] -- require
            # it explicitly True rather than defaulting when
            # absent, since other engines' verdict payloads use a
            # different field ("complete", not "success") whose
            # true/false state this code can't read here. A
            # missing or falsy "success" must never enrich, or a
            # failed run could report a false done_marker match.
            # A flat event (codexloop's shape) is its own payload:
            # success/complete/done_marker/usage live at the top
            # level, so an empty dict here would discard exactly
            # the fields every consumer downstream reads.
            if "payload" in raw:
                payload = dict(raw.get("payload", {}))
            else:
                payload = {
                    k: v
                    for k, v in raw.items()
                    if k not in {"event_type", "kind", "type", "at", "timestamp", "ts"}
                }
            if (
                kind == EventKind.VERDICT_RENDERED
                and "done_marker" not in payload
                and payload.get("success") is True
            ):
                payload["done_marker"] = self._descriptor.done_marker
            # Normalize the completion key: claudeloop's
            # verdict payloads say {"success": bool} while every
            # vibey consumer (run_and_record, the brief builder)
            # reads {"complete": bool}. Caught live: a real
            # claudeloop run finished its item, rendered
            # success=true, and the handler still failed it as
            # "did not report completion".
            if (
                kind == EventKind.VERDICT_RENDERED
                and "complete" not in payload
                and "success" in payload
            ):
                payload["complete"] = payload.get("success") is True
            # qwenloop and gptossloop end a run with a bare
            # {"type": "completed"} or {"type": "failed"} (qwenloop
            # application/runner.py): the event's name is the verdict.
            # Without this every sovereign BUILD session read as "did
            # not report completion" -- caught by the ULTRA proof run.
            raw_type = raw.get("type")
            if (
                kind == EventKind.VERDICT_RENDERED
                and "complete" not in payload
                and raw_type in {"completed", "failed"}
            ):
                payload["complete"] = raw_type == "completed"
                if payload["complete"]:
                    payload.setdefault("done_marker", self._descriptor.done_marker)

            # Translated event
            return EngineEvent(
                kind=kind.value,  # EventKind enum value
                at=at,
                payload=payload,
            )
        except (json.JSONDecodeError, KeyError, ValueError) as e:
            RunDirTailer.logger.warning(
                "event_parse_failed",
                run_id=str(run_id),
                line=line[:200],
                error=str(e),
            )
            return None
