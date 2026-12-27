# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from pathlib import Path

import pytest

from tests.infrastructure.ledger.test_full_ledger_writer import _event
from vibey.infrastructure.engine.models.guarded_ledger_writer import GuardedLedgerWriter
from vibey.infrastructure.engine.models.untrusted_path_error import UntrustedPathError
from vibey.infrastructure.engine.services.ledger_lines import LedgerLines


def test_it_writes_the_same_bytes_and_ref_as_the_plain_writer(tmp_path: Path) -> None:
    events = [_event(2), _event(1)]
    (tmp_path / "g").mkdir()
    guarded = tmp_path / "g" / ".vibey" / "handoff" / "ledger.jsonl"
    plain = tmp_path / "p" / "ledger.jsonl"
    guarded_ref = GuardedLedgerWriter()(events, guarded)
    plain_ref = LedgerLines.write_full_ledger(events, plain)
    assert guarded.read_bytes() == plain.read_bytes()
    assert guarded_ref == plain_ref


def test_a_planted_link_does_not_redirect_the_ledger(tmp_path: Path) -> None:
    worktree = tmp_path / "wt"
    worktree.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (worktree / ".vibey").symlink_to(outside)
    with pytest.raises(UntrustedPathError):
        GuardedLedgerWriter()([_event(1)], worktree / ".vibey" / "handoff" / "ledger.jsonl")
    assert list(outside.iterdir()) == []


def test_a_planted_link_at_the_file_does_not_overwrite_its_target(tmp_path: Path) -> None:
    worktree = tmp_path / "wt"
    (worktree / ".vibey" / "handoff").mkdir(parents=True)
    victim = tmp_path / "victim.txt"
    victim.write_text("keep")
    (worktree / ".vibey" / "handoff" / "ledger.jsonl").symlink_to(victim)
    with pytest.raises(UntrustedPathError):
        GuardedLedgerWriter()([_event(1)], worktree / ".vibey" / "handoff" / "ledger.jsonl")
    assert victim.read_text() == "keep"


def test_a_path_that_is_not_the_handoff_layout_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="handoff ledger"):
        GuardedLedgerWriter()([_event(1)], tmp_path / "ledger.jsonl")
