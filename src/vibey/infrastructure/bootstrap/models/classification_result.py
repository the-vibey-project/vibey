# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Attachment classifier — runs the four gates in fixed order.

Gate order: extension → MIME → size → magic-byte. Earlier gates are cheaper
and short-circuit later ones. Magic-byte is always the final authority;
on extension/magic-byte mismatch we pass through (bytes win) but bump
``attachment.mismatched_extension`` so dashboards can spot a spike of
attackers renaming files.
"""

from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.bootstrap.services.magic_bytes import MagicBytes


@dataclass
class ClassificationResult:
    allowed: bool
    kind: MagicBytes.ClassifiedKind | None
    reject_reason: str | None
    extension_mismatch: bool = False
