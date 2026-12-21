# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The marketplace store under the person's configuration folder (SP-LOOPS Task 7).

`update` fetches into a private staging folder, checks what arrived, moves it into place and only
then writes the lock; a failure at any step leaves the old copy and the old lock as they were.
"""

from __future__ import annotations

import json
import stat
from collections.abc import Collection, Sequence
from pathlib import Path

import pytest

from vibey.capabilities.runners.models.lock_entry import LockEntry
from vibey.capabilities.runners.models.lock_error import LockError
from vibey.capabilities.runners.models.marketplace_spec import MarketplaceSpec
from vibey.capabilities.runners.services.capability_lock import CapabilityLock
from vibey.domain.engine.models.marketplace_source_error import MarketplaceSourceError
from vibey.domain.engine.services.marketplace_source import MarketplaceSource
from vibey.infrastructure.engine.models.fetch_result import FetchResult
from vibey.infrastructure.engine.models.marketplace_fetch_error import MarketplaceFetchError
from vibey.infrastructure.engine.repositories.marketplace_store import MarketplaceStore
from vibey.infrastructure.engine.services.interfaces.marketplace_store_interface import (
    MarketplaceStoreInterface,
)

ACME = MarketplaceSpec("acme", "https://example.test/acme.git", "v1")
COMMIT = "a" * 40


def _manifest(plugins: Sequence[str] = ("lint",)) -> str:
    return json.dumps(
        {
            "name": "acme",
            "plugins": [{"name": p, "source": f"./plugins/{p}", "description": p} for p in plugins],
        }
    )


class FakeFetcher:
    """Plays a fetch: writes `files` into the staging folder, or raises `error`."""

    def __init__(self, files: dict[str, str] | None = None, error: Exception | None = None) -> None:
        self.files = (
            files
            if files is not None
            else {
                ".claude-plugin/marketplace.json": _manifest(),
                "plugins/lint/README.md": "# lint\n",
            }
        )
        self.error = error
        self.calls: list[tuple[MarketplaceSource, str | None, Path]] = []

    def fetch(self, source: MarketplaceSource, ref: str | None, into: Path) -> FetchResult:
        self.calls.append((source, ref, into))
        into.mkdir(mode=0o700)
        for relative, text in self.files.items():
            (into / relative).parent.mkdir(parents=True, exist_ok=True)
            (into / relative).write_text(text, encoding="utf-8")
        if self.error is not None:
            raise self.error
        return FetchResult(COMMIT, ())


def _store(tmp_path: Path, fetcher: FakeFetcher, **options: object) -> MarketplaceStore:
    return MarketplaceStore(
        tmp_path / "loops",
        fetchers={"git": fetcher, "local": fetcher},
        shipped_root=lambda: tmp_path / "wheel" / "marketplace",
        **options,  # type: ignore[arg-type]
    )


def _children(folder: Path) -> list[str]:
    return sorted(p.name for p in folder.iterdir()) if folder.exists() else []


def test_the_store_satisfies_its_interface(tmp_path: Path) -> None:
    assert isinstance(_store(tmp_path, FakeFetcher()), MarketplaceStoreInterface)


def test_its_folders_are_under_the_one_it_was_given(tmp_path: Path) -> None:
    store = _store(tmp_path, FakeFetcher())
    assert store.lock_path == tmp_path / "loops" / "lock.json"
    assert store.snapshots == tmp_path / "loops" / "snapshots"
    assert store.marketplaces == tmp_path / "loops" / "marketplaces"
    assert store.shipped_root() == tmp_path / "wheel" / "marketplace"


def test_the_store_folder_must_be_absolute(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="absolute"):
        MarketplaceStore(Path("loops"), fetchers={}, shipped_root=lambda: tmp_path)


def test_an_update_stores_the_verified_tree_and_then_locks_it(tmp_path: Path) -> None:
    fetcher = FakeFetcher()
    store = _store(tmp_path, fetcher)
    update = store.update(ACME)
    digest = CapabilityLock().digest_tree(update.root)
    assert update.entry == LockEntry("acme", ACME.source, "v1", digest)
    assert update.root == store.marketplaces / "acme" / digest.removeprefix("sha256:")
    assert update.fetched == FetchResult(COMMIT, ())
    assert CapabilityLock().read(store.lock_path) == (update.entry,)
    assert (update.root / "plugins/lint/README.md").read_text(encoding="utf-8") == "# lint\n"
    assert _children(store.marketplaces) == ["acme"]  # no staging folder is left
    assert stat.S_IMODE(store.marketplaces.stat().st_mode) == 0o700
    (source, ref, into) = fetcher.calls[0]
    assert (source.kind, source.protocol, ref) == ("git", "https", "v1")
    assert into.parent.parent == store.marketplaces and into.name == "tree"
    assert store.locked() == (update.entry,)
    assert store.roots(store.locked()) == {
        "acme": update.root,
        "vibey": tmp_path / "wheel" / "marketplace",
    }


def test_a_local_folder_source_goes_to_the_local_fetcher(tmp_path: Path) -> None:
    git, local = FakeFetcher(), FakeFetcher()
    store = MarketplaceStore(
        tmp_path / "loops", fetchers={"git": git, "local": local}, shipped_root=lambda: tmp_path
    )
    store.update(MarketplaceSpec("mine", "/srv/marketplace", None))
    assert (git.calls, [c[0].kind for c in local.calls]) == ([], ["local"])


@pytest.mark.parametrize(
    "spec",
    [
        MarketplaceSpec("acme", "ext::sh -c x", None),
        MarketplaceSpec("acme", "file:///srv/x", None),
        MarketplaceSpec("acme", "https://example.test/x.git", "--upload-pack=x"),
    ],
)
def test_a_source_or_ref_vibey_will_not_fetch_is_refused_before_any_fetch(
    tmp_path: Path, spec: MarketplaceSpec
) -> None:
    fetcher = FakeFetcher()
    with pytest.raises(MarketplaceSourceError):
        _store(tmp_path, fetcher).update(spec)
    assert fetcher.calls == []


def _locked_once(tmp_path: Path) -> tuple[MarketplaceStore, bytes, Path]:
    store = _store(tmp_path, FakeFetcher())
    first = store.update(ACME)
    return store, store.lock_path.read_bytes(), first.root


@pytest.mark.parametrize(
    ("fetcher", "reason"),
    [
        (FakeFetcher(error=MarketplaceFetchError("git fetch failed")), "git fetch failed"),
        (FakeFetcher(files={"README.md": "no manifest"}), "is not a marketplace"),
        (
            FakeFetcher(files={".claude-plugin/marketplace.json": "{not json"}),
            "is not a marketplace",
        ),
        (FakeFetcher(files={"big.bin": "x" * 64}), "more than 32 bytes"),
    ],
)
def test_a_failed_update_leaves_the_old_copy_and_the_old_lock(
    tmp_path: Path, fetcher: FakeFetcher, reason: str
) -> None:
    store, lock_before, old_root = _locked_once(tmp_path)
    failing = _store(tmp_path, fetcher, max_bytes=32)
    with pytest.raises(MarketplaceFetchError, match=reason):
        failing.update(ACME)
    assert store.lock_path.read_bytes() == lock_before
    assert (old_root / "plugins/lint/README.md").is_file()
    assert _children(store.marketplaces) == ["acme"]
    assert _children(store.marketplaces / "acme") == [old_root.name]


def test_a_new_tree_replaces_the_old_copy_once_it_is_locked(tmp_path: Path) -> None:
    store, _, old_root = _locked_once(tmp_path)
    newer = FakeFetcher(
        files={".claude-plugin/marketplace.json": _manifest(("lint", "fmt")), "plugins/x": "y"}
    )
    update = _store(tmp_path, newer).update(ACME)
    assert update.root != old_root
    assert _children(store.marketplaces / "acme") == [update.root.name]
    assert CapabilityLock().read(store.lock_path) == (update.entry,)


def test_the_same_tree_again_keeps_its_folder(tmp_path: Path) -> None:
    store, lock_before, old_root = _locked_once(tmp_path)
    assert store.update(ACME).root == old_root
    assert store.lock_path.read_bytes() == lock_before


def test_a_damaged_copy_of_the_same_tree_is_replaced(tmp_path: Path) -> None:
    store, _, old_root = _locked_once(tmp_path)
    (old_root / "plugins/lint/README.md").write_text("tampered\n", encoding="utf-8")
    update = store.update(ACME)
    assert update.root == old_root
    assert (old_root / "plugins/lint/README.md").read_text(encoding="utf-8") == "# lint\n"


def test_a_lock_that_cannot_be_written_removes_the_new_copy_and_keeps_the_old(
    tmp_path: Path,
) -> None:
    store, lock_before, old_root = _locked_once(tmp_path)

    class Refusing(CapabilityLock):
        def update(
            self, path: Path, put: Sequence[LockEntry] = (), drop: Collection[str] = ()
        ) -> tuple[LockEntry, ...]:
            raise PermissionError(13, "Permission denied", str(path))

    newer = FakeFetcher(files={".claude-plugin/marketplace.json": _manifest(()), "n": "n"})
    with pytest.raises(MarketplaceFetchError, match="cannot be locked: .*Permission denied"):
        _store(tmp_path, newer, locker=Refusing()).update(ACME)
    assert store.lock_path.read_bytes() == lock_before
    assert _children(store.marketplaces / "acme") == [old_root.name]


def test_a_tree_that_cannot_be_listed_is_refused(tmp_path: Path) -> None:
    import os

    fetcher = FakeFetcher(
        files={".claude-plugin/marketplace.json": _manifest(()), "plugins/.keep": ""}
    )

    class WithFifo(FakeFetcher):
        def fetch(self, source: MarketplaceSource, ref: str | None, into: Path) -> FetchResult:
            result = fetcher.fetch(source, ref, into)
            os.mkfifo(into / "pipe")
            return result

    store = _store(tmp_path, WithFifo())
    with pytest.raises(MarketplaceFetchError, match="cannot be locked: .*not a file, folder"):
        store.update(ACME)
    assert not store.lock_path.exists()
    assert _children(store.marketplaces) == []


def test_roots_name_only_locked_person_added_marketplaces_and_the_shipped_one(
    tmp_path: Path,
) -> None:
    store = _store(tmp_path, FakeFetcher())
    digest = "sha256:" + "b" * 64
    entries = (
        LockEntry("vibey", "vibey-engine 1.0.0", None, "sha256:" + "c" * 64),
        LockEntry("acme", ACME.source, "v1", digest),
    )
    assert store.roots(entries, declared=["acme", "beta"]) == {
        "vibey": tmp_path / "wheel" / "marketplace",
        "acme": store.marketplaces / "acme" / ("b" * 64),
        "beta": store.marketplaces / "beta",
    }


def test_a_lock_failure_keeps_a_copy_the_update_did_not_make(tmp_path: Path) -> None:
    store, lock_before, old_root = _locked_once(tmp_path)

    class Refusing(CapabilityLock):
        def update(
            self, path: Path, put: Sequence[LockEntry] = (), drop: Collection[str] = ()
        ) -> tuple[LockEntry, ...]:
            raise LockError(f"{path}: checksum does not match its entries")

    with pytest.raises(MarketplaceFetchError, match="cannot be locked: .*checksum"):
        _store(tmp_path, FakeFetcher(), locker=Refusing()).update(ACME)
    assert (old_root / "plugins/lint/README.md").is_file()
    assert store.lock_path.read_bytes() == lock_before


def test_a_copy_of_the_same_name_that_cannot_be_hashed_is_replaced(tmp_path: Path) -> None:
    import os

    store, _, old_root = _locked_once(tmp_path)
    os.mkfifo(old_root / "pipe")
    assert store.update(ACME).root == old_root
    assert not (old_root / "pipe").exists()


# -- review 1: one lock across place, lock and prune; OSError; stale staging -------------------


def _other_tree(label: str) -> FakeFetcher:
    return FakeFetcher(
        files={".claude-plugin/marketplace.json": _manifest(()), "version.txt": label}
    )


def test_an_update_finishing_inside_another_ones_fetch_cannot_delete_the_locked_copy(
    tmp_path: Path,
) -> None:
    """B runs whole while A is still fetching (the branch moved between them); A then commits.
    Whatever finishes last, the lock names a copy that exists, and only unnamed copies go."""
    inner = _store(tmp_path, _other_tree("B"))

    class FetchingWhileBUpdates(FakeFetcher):
        def fetch(self, source: MarketplaceSource, ref: str | None, into: Path) -> FetchResult:
            inner.update(ACME)  # B: places, locks and prunes, all inside A's fetch
            return _other_tree("A").fetch(source, ref, into)

    outer = _store(tmp_path, FetchingWhileBUpdates())
    a = outer.update(ACME)
    (entry,) = CapabilityLock().read(outer.lock_path)
    assert entry == a.entry
    assert (a.root / "version.txt").read_text(encoding="utf-8") == "A"
    assert _children(outer.marketplaces / "acme") == [a.root.name]


def test_an_update_that_meets_another_holding_the_lock_waits_then_gives_up(
    tmp_path: Path,
) -> None:
    """A holds the lock's file lock from placing its copy to pruning; B, a second store with
    its own lock, tries to commit meanwhile (driven from inside A's lock write, no threads):
    it waits the bounded time by a fake clock and fails, placing nothing, and A's copy stays."""
    from vibey.capabilities.runners.services.sidecar_lock import SidecarLock

    now = [0.0]

    def sleep(seconds: float) -> None:
        now[0] += seconds

    patient = SidecarLock(clock=lambda: now[0], sleep=sleep, timeout_seconds=1.0)
    other = _store(tmp_path, _other_tree("B"), locker=CapabilityLock(file_lock=patient))
    errors: list[str] = []

    class OverlappingLock(CapabilityLock):
        def update(
            self, path: Path, put: Sequence[LockEntry] = (), drop: Collection[str] = ()
        ) -> tuple[LockEntry, ...]:
            try:
                other.update(ACME)
            except MarketplaceFetchError as exc:
                errors.append(str(exc))
            assert len(_children(other.marketplaces / "acme")) == 1  # B placed nothing
            return super().update(path, put, drop)

    a = _store(tmp_path, _other_tree("A"), locker=OverlappingLock()).update(ACME)
    assert len(errors) == 1 and "cannot be locked" in errors[0] and "another vibey" in errors[0]
    assert CapabilityLock().read(a.root.parents[2] / "lock.json") == (a.entry,)
    assert _children(a.root.parent) == [a.root.name]


def test_a_lock_that_cannot_be_read_back_removes_no_copy(tmp_path: Path) -> None:
    store, _, old_root = _locked_once(tmp_path)

    class UnreadableAfterWriting(CapabilityLock):
        def __init__(self) -> None:
            super().__init__()
            self.written = False

        def update(
            self, path: Path, put: Sequence[LockEntry] = (), drop: Collection[str] = ()
        ) -> tuple[LockEntry, ...]:
            result = super().update(path, put, drop)
            self.written = True
            return result

        def read(self, path: Path) -> tuple[LockEntry, ...]:
            if self.written:
                raise LockError(f"{path}: checksum does not match its entries")
            return super().read(path)

    update = _store(tmp_path, _other_tree("new"), locker=UnreadableAfterWriting()).update(ACME)
    assert sorted(_children(store.marketplaces / "acme")) == sorted(
        [old_root.name, update.root.name]
    )


def test_a_failure_of_the_stores_own_folders_is_a_fetch_error(tmp_path: Path) -> None:
    error = PermissionError(13, "Permission denied", "/somewhere")
    with pytest.raises(MarketplaceFetchError, match="acme cannot be updated: .*Permission denied"):
        _store(tmp_path, FakeFetcher(error=error)).update(ACME)


def _aged(path: Path, stamp: float) -> None:
    import os

    os.utime(path, (stamp, stamp), follow_symlinks=False)


def test_an_update_sweeps_staging_folders_a_killed_update_left(tmp_path: Path) -> None:
    store = _store(tmp_path, FakeFetcher(), clock=lambda: 10_000.0, stale_seconds=600.0)
    store.marketplaces.mkdir(parents=True)
    old = store.marketplaces / ".staging-old"
    (old / "tree" / ".git").mkdir(parents=True)
    bare = store.marketplaces / ".staging-bare"  # killed before its tree was made
    bare.mkdir()
    linked = store.marketplaces / ".staging-linked"  # its tree is a symlink: never followed
    linked.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "keep").write_text("keep", encoding="utf-8")
    (linked / "tree").symlink_to(outside)
    for path in (old / "tree" / ".git", old / "tree", old, bare, linked / "tree", linked):
        _aged(path, 9_000.0)
    (store.marketplaces / ".staging-link").symlink_to(outside)
    _aged(store.marketplaces / ".staging-link", 1.0)
    (store.marketplaces / ".staging-file").write_text("x", encoding="utf-8")
    _aged(store.marketplaces / ".staging-file", 1.0)
    store.update(ACME)
    assert _children(store.marketplaces) == [".staging-file", ".staging-link", "acme"]
    assert (outside / "keep").read_text(encoding="utf-8") == "keep"


def test_a_staging_folder_still_changing_inside_is_not_swept(tmp_path: Path) -> None:
    """Its own mtime is old, but git is still writing into its tree: a live update owns it."""
    store = _store(tmp_path, FakeFetcher(), clock=lambda: 10_000.0, stale_seconds=600.0)
    live = store.marketplaces / ".staging-live"
    (live / "tree" / ".git").mkdir(parents=True)
    _aged(live / "tree" / ".git", 9_990.0)
    for path in (live / "tree", live):
        _aged(path, 9_000.0)
    store.update(ACME)
    assert ".staging-live" in _children(store.marketplaces)


def test_a_staging_folder_that_cannot_be_looked_into_is_left(tmp_path: Path) -> None:
    import os

    store = _store(tmp_path, FakeFetcher(), clock=lambda: 10_000.0, stale_seconds=600.0)
    closed = store.marketplaces / ".staging-closed"
    closed.mkdir(parents=True)
    _aged(closed, 1.0)
    closed.chmod(0o000)
    try:
        if os.access(closed, os.R_OK):  # root reads anything: the case cannot be made here
            pytest.skip("running as root")
        store.update(ACME)
        assert ".staging-closed" in _children(store.marketplaces)
    finally:
        closed.chmod(0o700)
