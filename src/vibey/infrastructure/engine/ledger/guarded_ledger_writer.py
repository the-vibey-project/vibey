# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The handoff ledger, written into a worktree a container session may have shaped.

`write_full_ledger` writes wherever it is told. The ledger lives at
`<worktree>/.vibey/handoff/ledger.jsonl`, in the worktree the outgoing session had mounted
read-write, so that session could have made `.vibey` or `handoff` a symlink to a host path
and the host would have overwritten whatever it points at with ledger lines.
`GuardedLedgerWriter` writes it through `ContainedFiles` (no link followed, inside the worktree),
and satisfies the same `(events, path) -> LedgerRef` shape the wind-down hand-off expects.
"""

from collections.abc import Sequence
from pathlib import Path

from vibey.domain.engine.handoff import LedgerRef
from vibey.domain.engine.ledger import LedgerEvent
from vibey.infrastructure.engine.engines.worktree_files import ContainedFiles
from vibey.infrastructure.engine.ledger.full_ledger_writer import LEDGER_LINES

_LAYOUT = (".vibey", "handoff", "ledger.jsonl")


class GuardedLedgerWriter:
    def __call__(
        self, events: Sequence[LedgerEvent], path: Path, *, uri: str = "handoff/ledger.jsonl"
    ) -> LedgerRef:
        if path.parts[-len(_LAYOUT) :] != _LAYOUT:
            raise ValueError(f"the handoff ledger is written at <worktree>/{'/'.join(_LAYOUT)}")
        ordered = sorted(events, key=lambda e: e.seq)
        text = "".join(LEDGER_LINES.encode(event) + "\n" for event in ordered)
        ContainedFiles(path.parents[len(_LAYOUT) - 1]).write_text(path, text)
        return LedgerRef.covering(ordered, uri=uri)
