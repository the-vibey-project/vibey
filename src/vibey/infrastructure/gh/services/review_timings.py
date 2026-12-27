# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""How long each request to the local model took, recorded -- and then read back as rates.

Measured 2026-10: on GitHub's `ubuntu-24.04-arm` CPU runner the sovereign review either
answered in 4 to 13 minutes or gave no verdict at about 158 to 160 minutes, eleven times.
Its deadline is scaled from `--prompt-tokens-per-second 40 --output-tokens-per-second 2`,
figures carried over from another machine, and nothing recorded what each request sent,
how long it was given, how long it ran, or what the model's own counters said. So before
anything about the deadline changes, it is measured:

- `RequestLog` is what `vibey-gh local-review` writes into its outcome record's `requests`:
  one entry per request attempt and one per one-token slot probe, each with what it sent,
  the deadline it was given and how that was derived, how long it took, its outcome in
  `vibey.infrastructure.gh.services.review_outcome`'s closed vocabulary, and -- when the model answered -- Ollama's
  own counters. Recording changes nothing a review decides.
- `ReviewTimings` (`vibey-gh review-timings`) reads those records back, read-only, and
  reports per model and runner the rates the model was observed to sustain, which requests
  timed out and at what size, and the rates a deadline could conservatively be scaled from
  -- a suggestion from a stated number of observations, never a measurement it did not make.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

from vibey.infrastructure.gh.services.interfaces.review_timings_interface import (
    ReviewTimingsInterface,
)
from vibey.infrastructure.gh.services.review_outcome import ReviewOutcome

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.timings_report import TimingsReport


class ReviewTimings(ReviewTimingsInterface):
    """Reads local-review outcome records and reports their request timings, read-only
    (`ReviewTimingsInterface`). `minimum` is the fewest answered requests a group needs for
    a suggestion; `by_name` keeps each runner name apart (a hosted runner's name is unique
    to its machine, so by default it is not part of the group); `clock` is the seam the
    report's read time comes from."""

    REQUEST = "request"

    SLOT_PROBE = "slot_probe"

    RUNNER_VARIABLES: dict[str, str] = {
        "environment": "RUNNER_ENVIRONMENT",
        "os": "RUNNER_OS",
        "arch": "RUNNER_ARCH",
        "name": "RUNNER_NAME",
    }

    _NANOSECONDS = 1_000_000_000

    _DURATIONS = (
        ("prompt_eval_duration", "prompt_eval_seconds"),
        ("eval_duration", "eval_seconds"),
        ("load_duration", "load_seconds"),
        ("total_duration", "total_seconds"),
    )

    MINIMUM_OBSERVATIONS = 5

    def __init__(
        self,
        *,
        minimum: int = MINIMUM_OBSERVATIONS,
        by_name: bool = False,
        clock: Callable[[], float] | None = None,
    ) -> None:
        if type(minimum) is not int or minimum < 1:
            raise ValueError("the minimum number of answered requests must be at least 1")
        self._minimum = minimum
        self._by_name = by_name
        self._clock = clock

    @staticmethod
    def _files(path: Path) -> list[Path]:
        if path.is_dir():
            return sorted(found for found in path.rglob("*.json") if found.is_file())
        return [path]

    def records(
        self, paths: Sequence[Path]
    ) -> tuple[list[tuple[str, Mapping[str, Any]]], list[tuple[str, str]]]:
        read: list[tuple[str, Mapping[str, Any]]] = []
        skipped: list[tuple[str, str]] = []
        for path in paths:
            if not path.exists():
                skipped.append((str(path), "no such file or directory"))
                continue
            for file in self._files(path):
                try:
                    record = json.loads(file.read_text(encoding="utf-8"))
                except (OSError, UnicodeDecodeError, ValueError) as error:
                    skipped.append((str(file), f"unreadable: {error}"))
                    continue
                schema = record.get("schema") if isinstance(record, dict) else None
                if schema != ReviewOutcome.LOCAL_SCHEMA:
                    why = (
                        f"not a local-review outcome record (schema {schema!r}, expected"
                        f" {ReviewOutcome.LOCAL_SCHEMA!r})"
                    )
                    skipped.append((str(file), why))
                    continue
                read.append((str(file), record))
        return read, skipped

    def report(self, paths: Sequence[Path]) -> TimingsReport:
        from vibey.infrastructure.gh.services.runner_label import RunnerLabel
        from vibey.infrastructure.gh.services.timings_group import TimingsGroup
        from vibey.infrastructure.gh.services.timings_report import TimingsReport

        read, skipped = self.records(paths)
        grouped: dict[tuple[str, ...], dict[str, Any]] = {}
        for _, record in read:
            model = str(record.get("model") or "") or "(model not recorded)"
            stated = RunnerLabel.from_record(record.get("runner"))
            # By default a runner's name is not part of its group: a hosted runner's is
            # unique to its machine, so every run would be a group of one.
            runner = (
                stated if self._by_name else RunnerLabel(stated.environment, stated.os, stated.arch)
            )
            key = (model, runner.environment, runner.os, runner.arch, runner.name)
            group = grouped.setdefault(
                key,
                {
                    "model": model,
                    "runner": runner,
                    "records": 0,
                    "untimed": 0,
                    "entries": [],
                    "names": set(),
                },
            )
            group["records"] += 1
            if not self._by_name and stated.name:
                group["names"].add(stated.name)
            requests = record.get("requests")
            if not isinstance(requests, list):
                group["untimed"] += 1
                continue
            group["entries"].extend(entry for entry in requests if isinstance(entry, Mapping))
        groups = tuple(
            TimingsGroup(
                model=said["model"],
                runner=said["runner"],
                records=said["records"],
                untimed=said["untimed"],
                entries=tuple(said["entries"]),
                names=tuple(sorted(said["names"])),
                minimum=self._minimum,
                with_name=self._by_name,
            )
            for _, said in sorted(grouped.items())
        )
        read_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime((self._clock or time.time)()))
        return TimingsReport(
            read_at=read_at,
            paths=tuple(str(path) for path in paths),
            read=tuple(path for path, _ in read),
            skipped=tuple(skipped),
            groups=groups,
        )

    # ------------------------------------------------------------------ the command

    @staticmethod
    def declare(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
        parser.add_argument(
            "paths",
            nargs="+",
            type=Path,
            metavar="PATH",
            help=(
                "a `local-review --outcome` record, or a directory searched recursively for"
                " them (a downloaded pr-review-sovereign artifact, say)"
            ),
        )
        parser.add_argument(
            "--minimum",
            type=int,
            default=ReviewTimings.MINIMUM_OBSERVATIONS,
            help=(
                "the fewest answered requests a group needs before rates are suggested"
                f" (default {ReviewTimings.MINIMUM_OBSERVATIONS})"
            ),
        )
        parser.add_argument(
            "--by-runner-name",
            action="store_true",
            help="keep each runner name apart; a hosted runner's name is unique to its machine",
        )
        parser.add_argument("--json", action="store_true", help="print the report as JSON")
        return parser

    @classmethod
    def dispatch(cls, args: argparse.Namespace) -> int:
        try:
            timings = cls(minimum=args.minimum, by_name=args.by_runner_name)
        except ValueError as error:
            print(f"vibey-gh review-timings: {error}", file=sys.stderr)
            return 2
        return timings.run(args.paths, as_json=args.json)

    def run(self, paths: Sequence[Path], *, as_json: bool = False) -> int:
        """Print the report; 0 when at least one record was read, 1 when none was."""
        report = self.report(paths)
        if as_json:
            print(json.dumps(report.as_json(), indent=2))
        else:
            print(report.render(), end="")
        if not report.read:
            print(
                "vibey-gh review-timings: no local-review outcome record was read",
                file=sys.stderr,
            )
            return 1
        return 0
