# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The handoff ledger, written into a worktree a container session may have shaped.

`write_full_ledger` writes wherever it is told. The ledger lives at
`<worktree>/.vibey/handoff/ledger.jsonl`, in the worktree the outgoing session had mounted
read-write, so that session could have made `.vibey` or `handoff` a symlink to a host path
and the host would have overwritten whatever it points at with ledger lines.
`GuardedLedgerWriter` writes it through `ContainedFiles` (no link followed, inside the worktree),
and satisfies the same `(events, path) -> LedgerRef` shape the wind-down hand-off expects.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.services.ledger_ref import LedgerRef
from vibey.infrastructure.engine.services.contained_files import ContainedFiles
from vibey.infrastructure.engine.services.ledger_lines import LedgerLines


class GuardedLedgerWriter:
    _LAYOUT = (".vibey", "handoff", "ledger.jsonl")

    def __call__(
        self, events: Sequence[LedgerEvent], path: Path, *, uri: str = "handoff/ledger.jsonl"
    ) -> LedgerRef:
        if path.parts[-len(GuardedLedgerWriter._LAYOUT) :] != GuardedLedgerWriter._LAYOUT:
            raise ValueError(
                f"the handoff ledger is written at <worktree>/{'/'.join(GuardedLedgerWriter._LAYOUT)}"
            )
        ordered = sorted(events, key=lambda e: e.seq)
        text = "".join(LedgerLines.ledger_lines().encode(event) + "\n" for event in ordered)
        ContainedFiles(path.parents[len(GuardedLedgerWriter._LAYOUT) - 1]).write_text(path, text)
        return LedgerRef.covering(ordered, uri=uri)
