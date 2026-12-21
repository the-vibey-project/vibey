# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class ReviewCanaryInterface(Protocol):
    """`vibey-gh review-canary`: measure, record, render, and say whether the floor holds."""

    def run(
        self, case_ids: Sequence[str] = ..., *, work: Path | None = ..., record: bool = ...
    ) -> dict[str, Any]:
        """Review every case (or `case_ids`), score them, and -- with `record` -- append the
        measurement to the ledger and render it. Returns the measurement."""
        ...

    def shard(self, index: int, of: int, *, out: Path, work: Path | None = ...) -> dict[str, Any]:
        """Review only the cases whose place in the corpus is `index` modulo `of`, and write
        what each review said -- unscored, beside the settings, corpus and conditions they
        were heard under -- to `out`. Records nothing. Returns what it wrote."""
        ...

    def merge(self, paths: Sequence[Path], *, record: bool = ...) -> dict[str, Any]:
        """The measurement the shard files at `paths` make together -- exactly the one an
        unsharded `run` of every case would have made -- recorded as `run` records it.
        `ValueError` unless they cover every case once, under one corpus, commit, model and
        set of settings."""
        ...

    def plan(self) -> dict[str, Any]:
        """What a sharded measurement needs: the model to serve, and one `I/N` per shard."""
        ...

    def status(self) -> dict[str, Any]:
        """Whether the latest recorded measurement meets the floor now: `meets_floor` True,
        False, or None when there is none, with every reason it does not."""
        ...

    @staticmethod
    def declare(self, parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
        """The command's subcommands and flags."""
        ...
