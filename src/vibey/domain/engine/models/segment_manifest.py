# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a sealed ledger segment says about its records without being decompressed
(vibey#114; ADR-0122 decision 5, proposed)."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SegmentManifest:
    """The plaintext's address, the two chain links around the segment and every record's
    `(seq, digest)` pair, in seq order."""

    plaintext_digest: str
    plaintext_bytes: int
    prev_link: str
    end_link: str
    chain_scheme: str
    event_digests: tuple[tuple[int, str], ...]
