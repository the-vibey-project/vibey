# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from enum import StrEnum


class SegmentWalkFindingKind(StrEnum):
    """One way a project's sealed segments can fail the hash walk (ADR-0122 decision 7)."""

    FOREIGN_PROJECT = "foreign_project"
    STORED_BYTES = "stored_bytes"
    RANGE_GAP = "range_gap"
    NO_MANIFEST = "no_manifest"
    CHAIN_SCHEME = "chain_scheme"
    LINK_MISMATCH = "link_mismatch"
    MANIFEST_RANGE = "manifest_range"
    RAW_TAIL = "raw_tail"
    RECORDS = "records"
    ARCHIVE_ENTRY = "archive_entry"
