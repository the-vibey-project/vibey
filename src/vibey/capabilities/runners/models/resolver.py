# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Final


class Resolver:
    """Turns a bundle into a locked, run-scoped snapshot (SP-LOOPS Task 6; design Decisions 1, 3 and
    10; Review Focus 3).

    **Which marketplaces.** Only those the enabled plugins come from: a declared marketplace nothing
    uses is not read, so a disabled plugin needs neither a lock nor a folder. Each is read from the
    folder `roots` maps its name to -- an absolute path the conductor takes from the person's own
    folders. The bundle's `source` is where `vibey loops marketplace update` fetches from; a run never
    reads it as a folder, and nothing here reads a project file.

    **The lock.** A person-added marketplace with no entry raises `UnlockedMarketplaceError` (a run
    never fetches or locks one); an entry that pins another source or ref than `[loops]` names, or a
    tree whose digest differs from the entry's, raises `LockMismatchError`. The shipped marketplace
    (`DEFAULT_MARKETPLACE_NAME`, the copy in the installed wheel) locks itself the first time it is
    used: its digest is written to the person's lock file beside every other entry. It locks itself
    again only when the shipped copy is a new one -- `shipped_source`, which the caller must give,
    names the installed release, so an upgrade is a new source, while the same source with other
    content is a mismatch. The name is reserved, so a network marketplace can never take this path.
    The shipped digest is scoped (`CapabilityLock.tree_records(root, within)`): the manifest and every
    plugin folder it lists, never Python bytecode, so a source checkout (whose marketplace folder also
    holds sources and tests), an installed wheel and a tree an import wrote `__pycache__` into all lock
    alike. A person-added marketplace is hashed whole, and its manifest is not read before its lock
    matches.

    **The copy.** Checking a tree and then loading from it leaves a window (`O_NOFOLLOW` guards only a
    path's last component), so a run never loads from a marketplace folder. The manifest and each
    selected plugin's folder are copied into a fresh 0700 folder under `snapshots` (`SnapshotCopier`:
    bytes only, no hard links, no symlinks, at most `max_snapshot_entries` entries and
    `max_snapshot_bytes` bytes for the whole snapshot), and the copy's own records are compared with
    the records whose digest matched the lock: a file swapped after the check is a `LockMismatchError`,
    never loaded. The manifest is then read again, from the copy, and the skills are indexed from the
    copy. A symlink inside a selected plugin is not copied and is named in the skipped rows, and so
    is an entry whose name is not plain visible text (`SafeText.is_plain`): it is left out with
    everything below it, and its row names the plain parent folder with the name escaped, so every
    path a snapshot carries stays a real `Path` and is still safe to print.

    **What a model or terminal sees.** A skill a disabled name names is dropped; a skill name two
    plugins share goes to the first in bundle order and the later one is a skipped row. Descriptions
    are made one safe line and capped at `description_limit` characters, and skipped reasons likewise
    (`SafeText`).

    Every resolve makes the run's own folder first, even for a bundle that enables no plugin, since
    the run's capability document is written into it (SP-LOOPS Phase 4, R1); the snapshot names it.
    On any failure the run's folder is removed, and only `CapabilityResolutionError` (and its two
    subclasses) escapes: a plain `ValueError` or `RuntimeError` (a `RecursionError`, say) from a
    collaborator is wrapped. Declared by
    `interfaces/resolver_interface.py::CapabilityResolverInterface`.
    """

    DESCRIPTION_MAX_CHARS: Final = 1024

    """The longest skill description a snapshot carries (design Decision 10: descriptions are loaded
up front into every loop's context)."""

    REASON_MAX_CHARS: Final = 1024

    """The longest skipped reason a snapshot carries."""

    SNAPSHOT_MAX_ENTRIES: Final = 10_000

    """The most folders and files one run's snapshot may hold, across its marketplaces."""

    SNAPSHOT_MAX_BYTES: Final = 64 * 1024 * 1024

    """The most bytes one run's snapshot may hold; vibey's whole shipped marketplace is about 15 MiB."""

    LINK_NOT_COPIED: Final = "a symlink, which a snapshot never copies"

    UNPLAIN_NAME: Final = (
        "holds {}, whose name is not plain visible text (a control, bidi or invisible character); "
        "a snapshot never copies it"
    )

    """The reason for an entry left out for its name: the row names its parent folder, and the name
appears only escaped (`ascii()`), so nothing a row carries can drive a terminal."""

    COPY_CHANGED: Final = "a file changed while it was copied into the run's snapshot"

    _RUN_PREFIX: Final = "run-"

    _SYMLINK: Final = "L"
