# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class ChainFindingKind(StrEnum):
    """Every way a walk can disagree with what it was given."""

    DIGEST_MISMATCH = "digest_mismatch"
    """The stored digest is not the digest of the stored payload."""
    FOREIGN_PROJECT = "foreign_project"
    """The event belongs to a different project than the chain being walked."""
    SEQ_DUPLICATE = "seq_duplicate"
    """Two events claim the same seq."""
    SEQ_GAP = "seq_gap"
    """Seqs skip; events are missing between two that are present."""
    UNANCHORED_WINDOW = "unanchored_window"
    """The walk starts after seq 1 with no link to start from, so it began at
    genesis and its links are not the ledger's own."""
    ANCHOR_MISMATCH = "anchor_mismatch"
    """A link the caller already trusts differs from the recomputed one."""
    ANCHOR_UNREACHED = "anchor_unreached"
    """The caller trusts a link at a seq the walk never reached, so it was not
    checked -- reported rather than silently passed."""
