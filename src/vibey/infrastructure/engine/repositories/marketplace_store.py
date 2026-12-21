# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The marketplaces a person added, fetched and locked on their word (SP-LOOPS Task 7; design
Decision 1; Review Focus 3).

Everything lives in one folder of the person's own, `<configuration folder>/loops` (never the
folder vibey runs in): `lock.json` (`CapabilityLock`), `marketplaces/<name>/<digest hex>/` (one
fetched tree per marketplace, named by what it hashed to) and `snapshots/run-*/` (each run's
verified copy, made by `CapabilityResolver`).

**An update commits at the lock.** `update` fetches into a fresh 0700 staging folder inside
`marketplaces/` (a git source through `GitMarketplaceFetcher`, an absolute folder through
`LocalMarketplaceCopier`, chosen by `MarketplaceSourceRule`, which refuses anything else before
any fetch), then checks what arrived: at most `max_bytes`, a tree `CapabilityLock` can hash (no
FIFO or device, at most its entry cap) and a manifest `MarketplaceManifest` reads. Only then is the
tree renamed into `marketplaces/<name>/<digest hex>` and the lock entry -- marketplace, source, ref,
digest -- written (`CapabilityLock.update`, under its file lock). A copy the lock does not name
yet is never read by a run, so a failure at any step leaves the old copy and the old lock as they
were; the staging folder is always removed, and so is the new copy when the lock cannot be
written. Once the lock names the new copy the older ones are removed.

The size cap is checked after the fetch, so a hostile remote can still fill the disk for as long
as git's deadline allows; the fetch is shallow and of one ref. Declared by
`interfaces/marketplace_store_interface.py::MarketplaceStoreInterface`.
"""

from __future__ import annotations

import os
import shutil
import stat
import tempfile
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Final

from vibey.capabilities.runners.models.defaults import Defaults
from vibey.capabilities.runners.models.lock_entry import LockEntry
from vibey.capabilities.runners.models.lock_error import LockError
from vibey.capabilities.runners.models.manifest_error import ManifestError
from vibey.capabilities.runners.models.marketplace_spec import MarketplaceSpec
from vibey.capabilities.runners.services.capability_lock import CapabilityLock
from vibey.capabilities.runners.services.interfaces.capability_lock_interface import (
    CapabilityLockInterface,
)
from vibey.capabilities.runners.services.interfaces.marketplace_manifest_interface import (
    MarketplaceManifestInterface,
)
from vibey.capabilities.runners.services.marketplace_manifest import MarketplaceManifest
from vibey.domain.engine.services.interfaces.marketplace_source_rule_interface import (
    MarketplaceSourceRuleInterface,
)
from vibey.domain.engine.services.marketplace_source import MarketplaceSource
from vibey.infrastructure.engine.models.marketplace_fetch_error import MarketplaceFetchError
from vibey.infrastructure.engine.models.marketplace_update import MarketplaceUpdate
from vibey.infrastructure.engine.repositories.interfaces.marketplace_store_interface import (
    MarketplaceStoreInterface,
)
from vibey.infrastructure.engine.services.git_marketplace_fetcher import GitMarketplaceFetcher
from vibey.infrastructure.engine.services.interfaces.marketplace_fetcher_interface import (
    MarketplaceFetcherInterface,
)
from vibey.infrastructure.engine.services.local_marketplace_copier import LocalMarketplaceCopier


class MarketplaceStore(MarketplaceStoreInterface):
    """Declared by `interfaces/marketplace_store_interface.py::MarketplaceStoreInterface`."""

    LOCK_FILE: Final = "lock.json"

    MARKETPLACES: Final = "marketplaces"

    SNAPSHOTS: Final = "snapshots"

    STALE_STAGING_SECONDS: Final = 12 * GitMarketplaceFetcher.TIMEOUT_SECONDS

    """A staging folder with no change this long outlived any update -- git's whole deadline
(`TIMEOUT_SECONDS`), the lock's bounded wait and a large local copy, with a wide margin: a killed
update left it, and the next update removes it."""

    _STAGING: Final = ".staging-"

    _TREE: Final = "tree"

    def __init__(
        self,
        folder: Path,
        *,
        fetchers: Mapping[str, MarketplaceFetcherInterface],
        shipped_root: Callable[[], Path],
        locker: CapabilityLockInterface | None = None,
        manifest: MarketplaceManifestInterface | None = None,
        rule: MarketplaceSourceRuleInterface = MarketplaceSource.marketplace_source_rule(),
        max_bytes: int = LocalMarketplaceCopier.MAX_BYTES,
        clock: Callable[[], float] = time.time,
        stale_seconds: float = STALE_STAGING_SECONDS,
    ) -> None:
        if not folder.is_absolute():
            raise ValueError(f"the loops store must be an absolute folder, not {folder}")
        self._folder = folder
        self._fetchers = fetchers
        self._shipped_root = shipped_root
        self._locker = locker or CapabilityLock()
        self._manifest = manifest or MarketplaceManifest()
        self._rule = rule
        self._max_bytes = max_bytes
        self._clock = clock
        self._stale = stale_seconds

    @property
    def lock_path(self) -> Path:
        return self._folder / MarketplaceStore.LOCK_FILE

    @property
    def marketplaces(self) -> Path:
        return self._folder / MarketplaceStore.MARKETPLACES

    @property
    def snapshots(self) -> Path:
        return self._folder / MarketplaceStore.SNAPSHOTS

    def shipped_root(self) -> Path:
        return self._shipped_root()

    def locked(self) -> tuple[LockEntry, ...]:
        return self._locker.read(self.lock_path)

    def update(self, spec: MarketplaceSpec) -> MarketplaceUpdate:
        source = self._rule.classify(spec.source)
        if spec.ref is not None:
            self._rule.check_ref(spec.ref)
        try:
            return self._update(spec, source)
        except OSError as exc:  # the store's own folders: a full disk, a folder not yours, ...
            raise MarketplaceFetchError(f"{spec.name} cannot be updated: {exc}") from exc

    def _update(self, spec: MarketplaceSpec, source: MarketplaceSource) -> MarketplaceUpdate:
        self.marketplaces.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(self.marketplaces, 0o700)
        self._sweep()
        staging = Path(tempfile.mkdtemp(prefix=MarketplaceStore._STAGING, dir=self.marketplaces))
        try:
            fetched = self._fetchers[source.kind].fetch(
                source, spec.ref, staging / MarketplaceStore._TREE
            )
            digest = self._checked(spec.name, staging / MarketplaceStore._TREE)
            entry = LockEntry(spec.name, spec.source, spec.ref, digest)
            try:
                with self._locker.exclusive(self.lock_path):
                    root = self._committed(spec.name, staging / MarketplaceStore._TREE, entry)
            except LockError as exc:  # another update held the lock past the bounded wait
                raise MarketplaceFetchError(f"{spec.name} cannot be locked: {exc}") from exc
        finally:
            shutil.rmtree(staging, ignore_errors=True)
        return MarketplaceUpdate(entry, root, fetched)

    def _committed(self, name: str, tree: Path, entry: LockEntry) -> Path:
        """Under the lock's own file lock: the copy placed, its entry written, and only then
        every copy the lock no longer names removed. Neither of two overlapping updates can
        remove the copy the lock names when the other finishes."""
        root, made = self._placed(name, tree, entry.digest)
        try:
            self._locker.update(self.lock_path, put=[entry])
        except (LockError, OSError) as exc:
            if made:
                shutil.rmtree(root, ignore_errors=True)
            raise MarketplaceFetchError(f"{name} cannot be locked: {exc}") from exc
        self._forget(name)
        return root

    def roots(self, lock: Sequence[LockEntry], declared: Iterable[str] = ()) -> dict[str, Path]:
        roots = {name: self.marketplaces / name for name in declared}
        roots[Defaults.DEFAULT_MARKETPLACE_NAME] = self._shipped_root()
        for entry in lock:
            if entry.marketplace != Defaults.DEFAULT_MARKETPLACE_NAME:
                roots[entry.marketplace] = self._version(entry.marketplace, entry.digest)
        return roots

    # -- the steps of an update ----------------------------------------------------------------

    def _checked(self, name: str, tree: Path) -> str:
        """The tree's digest, once it is small enough, hashable and a marketplace."""
        size = self._size(tree)
        if size > self._max_bytes:
            raise MarketplaceFetchError(
                f"{name} holds more than {self._max_bytes} bytes ({size}); it is not stored"
            )
        try:
            digest = self._locker.digest_tree(tree)
        except (LockError, OSError) as exc:
            raise MarketplaceFetchError(f"{name} cannot be locked: {exc}") from exc
        try:
            self._manifest.read(tree)
        except (ManifestError, ValueError, RuntimeError) as exc:
            raise MarketplaceFetchError(f"{name} is not a marketplace: {exc}") from exc
        return digest

    def _placed(self, name: str, tree: Path, digest: str) -> tuple[Path, bool]:
        """`tree` moved to its version folder, and whether this update made that folder. A
        folder already there with the same digest is kept; one whose content no longer hashes
        to its name is replaced."""
        root = self._version(name, digest)
        root.parent.mkdir(mode=0o700, exist_ok=True)
        if root.exists():
            try:
                if self._locker.digest_tree(root) == digest:
                    return root, False
            except (LockError, OSError):
                pass  # a copy that cannot even be hashed is replaced like a changed one
            shutil.rmtree(root)
        os.rename(tree, root)
        return root, True

    def _forget(self, name: str) -> None:
        """Removes every copy of `name` the lock, read again now, does not name. A lock that
        cannot be read removes nothing."""
        try:
            named = {
                entry.digest.removeprefix("sha256:")
                for entry in self._locker.read(self.lock_path)
                if entry.marketplace == name
            }
        except LockError:
            return
        for folder in (self.marketplaces / name).iterdir():
            if folder.name not in named:
                shutil.rmtree(folder, ignore_errors=True)

    def _sweep(self) -> None:
        """Removes `.staging-*` folders an update left behind when it was killed: those with no
        change for `stale_seconds` -- the newest mtime of the folder, its entries and the entries
        of its `tree` -- which is past any live update's deadline. A symlink or file is left, and
        so is a folder that vanishes or cannot be looked at meanwhile: another update may own
        it."""
        cutoff = self._clock() - self._stale
        for entry in os.scandir(self.marketplaces):
            if not entry.name.startswith(MarketplaceStore._STAGING):
                continue
            try:
                status = entry.stat(follow_symlinks=False)
                if not stat.S_ISDIR(status.st_mode):
                    continue
                newest = self._newest(Path(entry.path), status.st_mtime)
            except OSError:
                continue
            if newest < cutoff:
                shutil.rmtree(entry.path, ignore_errors=True)

    @staticmethod
    def _newest(staging: Path, own: float) -> float:
        """The latest change in a staging folder: itself, its entries and its tree's entries."""
        newest = own
        for folder in (staging, staging / MarketplaceStore._TREE):
            if not os.path.lexists(folder) or os.path.islink(folder):
                continue
            for entry in os.scandir(folder):
                newest = max(newest, entry.stat(follow_symlinks=False).st_mtime)
        return newest

    def _version(self, name: str, digest: str) -> Path:
        return self.marketplaces / name / digest.removeprefix("sha256:")

    @staticmethod
    def _size(tree: Path) -> int:
        """Bytes of the regular files under `tree`, never following a link."""
        total = 0
        for folder, _, files in os.walk(tree):
            for file in files:
                status = os.lstat(Path(folder) / file)
                if stat.S_ISREG(status.st_mode):
                    total += status.st_size
        return total
