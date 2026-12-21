# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import os
import shlex
import shutil
from collections.abc import Callable, Sequence
from pathlib import Path

import typer

from vibey.application.engine.services.interfaces.loops_bundle_settings_interface import (
    LoopsBundleSettingsInterface,
)
from vibey.application.engine.services.interfaces.trusted_table_reader_interface import (
    TrustedTableReaderInterface,
)
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.capabilities.runners.models.bundle_error import BundleError
from vibey.capabilities.runners.models.capability_resolution_error import CapabilityResolutionError
from vibey.capabilities.runners.models.capability_snapshot import CapabilitySnapshot
from vibey.capabilities.runners.models.defaults import Defaults
from vibey.capabilities.runners.models.lock_entry import LockEntry
from vibey.capabilities.runners.models.lock_error import LockError
from vibey.capabilities.runners.models.marketplace_spec import MarketplaceSpec
from vibey.capabilities.runners.services.bundle_spec import BundleSpec
from vibey.capabilities.runners.services.interfaces.bundle_spec_interface import BundleSpecInterface
from vibey.capabilities.runners.services.interfaces.capability_resolver_interface import (
    CapabilityResolverInterface,
)
from vibey.capabilities.runners.services.interfaces.safe_text_interface import SafeTextInterface
from vibey.capabilities.runners.services.interfaces.sidecar_lock_interface import (
    SidecarLockInterface,
)
from vibey.capabilities.runners.services.safe_text import SafeText
from vibey.cli.engine.models._stop import _Stop
from vibey.cli.engine.services.interfaces.loops_bundle_commands_interface import (
    LoopsBundleCommandsInterface,
)
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.marketplace_source_error import MarketplaceSourceError
from vibey.domain.engine.services.interfaces.marketplace_source_rule_interface import (
    MarketplaceSourceRuleInterface,
)
from vibey.domain.engine.services.marketplace_source import MarketplaceSource
from vibey.infrastructure.engine.models.marketplace_fetch_error import MarketplaceFetchError
from vibey.infrastructure.engine.services.interfaces.marketplace_store_interface import (
    MarketplaceStoreInterface,
)
from vibey.infrastructure.engine.services.interfaces.snapshot_pruner_interface import (
    SnapshotPrunerInterface,
)
from vibey.infrastructure.engine.services.interfaces.toml_trusted_table_writer_interface import (
    TomlTrustedTableWriterInterface,
)


class LoopsBundleCommands(LoopsBundleCommandsInterface):
    """Declared by `LoopsBundleCommandsInterface`. Every collaborator is a seam; the defaults
    are the composition root's (`bootstrap.py`)."""

    def __init__(
        self,
        *,
        user_config: Callable[[], Path] = lambda: BootstrapSupport.acp_user_config(),
        settings: LoopsBundleSettingsInterface | None = None,
        reader: TrustedTableReaderInterface | None = None,
        writer: TomlTrustedTableWriterInterface | None = None,
        store: Callable[
            [Path], MarketplaceStoreInterface
        ] = BootstrapSupport.loops_marketplace_store,
        resolver: Callable[[MarketplaceStoreInterface], CapabilityResolverInterface] = (
            BootstrapSupport.loops_resolver
        ),
        pruner: SnapshotPrunerInterface | None = None,
        config_lock: SidecarLockInterface | None = None,
        shipped_source: Callable[[], str] = BootstrapSupport.loops_shipped_source,
        rule: MarketplaceSourceRuleInterface = MarketplaceSource.marketplace_source_rule(),
        text: SafeTextInterface | None = None,
        echo: Callable[[str], object] = typer.echo,
    ) -> None:
        self._user_config = user_config
        self._settings = settings or BootstrapSupport.loops_bundle_settings()
        self._reader = reader or BootstrapSupport.loops_table_reader()
        self._writer = writer or BootstrapSupport.loops_table_writer()
        self._store = store
        self._resolver = resolver
        self._pruner = pruner or BootstrapSupport.loops_snapshot_pruner()
        self._config_lock = config_lock or BootstrapSupport.loops_config_lock()
        self._shipped_source = shipped_source
        self._rule = rule
        self._text = text or SafeText()
        self._echo = echo

    # -- marketplaces --------------------------------------------------------------------------

    def marketplace_add(self, name: str, source: str, ref: str | None) -> int:
        from vibey.cli.engine.services.loops_bundle import LoopsBundle

        def change(raw: dict[str, object]) -> tuple[str, bool]:
            try:
                kind = self._rule.classify(source).kind
                if ref is not None and kind == "local":
                    raise _Stop(
                        LoopsBundle.EXIT_USAGE, f"{source}: a local folder has no ref to pin"
                    )
                if ref is not None:
                    self._rule.check_ref(ref)
            except MarketplaceSourceError as exc:
                raise _Stop(LoopsBundle.EXIT_USAGE, str(exc)) from exc
            entry: dict[str, object] = {"name": name, "source": source}
            if ref is not None:
                entry["ref"] = ref
            raw["marketplaces"] = [*self._rows(raw, "marketplaces"), entry]
            return (
                self._clean(
                    f"added the marketplace {name} ({source}); nothing is fetched until "
                    f"`vibey loops marketplace update {name}`"
                ),
                True,
            )

        return self._guarded(lambda: self._change(change))

    def marketplace_update(self, name: str | None) -> int:
        return self._guarded(lambda: self._update(name))

    def _update(self, name: str | None) -> int:
        from vibey.cli.engine.services.loops_bundle import LoopsBundle

        bundle = self._bundle()
        declared = {spec.name: spec for spec in bundle.marketplaces}
        if name is None:
            targets = [Defaults.DEFAULT_MARKETPLACE_NAME, *declared]
        elif name == Defaults.DEFAULT_MARKETPLACE_NAME or name in declared:
            targets = [name]
        else:
            shown = self._clean(name)
            raise _Stop(
                LoopsBundle.EXIT_USAGE,
                f"{shown} is not a marketplace in [loops]; add it with "
                f"`vibey loops marketplace add {shown} SOURCE`",
            )
        store = self._store(self._user_config())
        code = 0
        for target in targets:
            spec = declared.get(target)
            try:
                if spec is None:
                    self._update_shipped(store)
                else:
                    self._update_declared(store, spec)
            except _Stop as stop:
                self._echo(stop.message)
                code = max(code, stop.code)
        return code

    def _update_shipped(self, store: MarketplaceStoreInterface) -> None:
        from vibey.cli.engine.services.loops_bundle import LoopsBundle

        try:
            entry = self._resolver(store).lock_shipped(store.shipped_root())
        except (CapabilityResolutionError, OSError) as exc:
            raise _Stop(LoopsBundle.EXIT_FAILED, f"vibey not updated: {self._clean(exc)}") from exc
        self._echo(self._clean(f"vibey locked {entry.digest} ({entry.source})"))

    def _update_declared(self, store: MarketplaceStoreInterface, spec: MarketplaceSpec) -> None:
        from vibey.cli.engine.services.loops_bundle import LoopsBundle

        try:
            update = store.update(spec)
        except MarketplaceSourceError as exc:
            raise _Stop(LoopsBundle.EXIT_USAGE, f"{spec.name} not updated: {exc}") from exc
        except (MarketplaceFetchError, OSError) as exc:
            raise _Stop(
                LoopsBundle.EXIT_FAILED, f"{spec.name} not updated: {self._clean(exc)}"
            ) from exc
        commit = update.fetched.commit
        at = f" at commit {commit}" if commit else ""
        self._echo(self._clean(f"{spec.name} locked {update.entry.digest}{at} from {spec.source}"))
        for path in update.fetched.left_out:
            self._echo(f"{spec.name} left out {self._clean(path)} (a symlink is never copied)")

    def marketplace_list(self, *, as_json: bool) -> int:
        return self._guarded(lambda: self._marketplace_list(as_json))

    def _marketplace_list(self, as_json: bool) -> int:
        bundle = self._bundle()
        store = self._store(self._user_config())
        lock = {entry.marketplace: entry for entry in self._locked(store)}
        rows = [self._shipped_row(lock.get(Defaults.DEFAULT_MARKETPLACE_NAME))]
        rows += [self._declared_row(spec, lock.get(spec.name)) for spec in bundle.marketplaces]
        if as_json:
            self._echo(json.dumps({"lock": str(store.lock_path), "marketplaces": rows}, indent=2))
            return 0
        for row in rows:
            at = f" at {row['ref']}" if row["ref"] else ""
            kind = "shipped" if row["shipped"] else "added"
            digest = f" {row['digest']}" if row["digest"] else ""
            self._echo(
                self._clean(f"{row['name']}  {kind}  {row['source']}{at}  {row['state']}{digest}")
            )
        return 0

    def _shipped_row(self, entry: LockEntry | None) -> dict[str, object]:
        from vibey.cli.engine.services.loops_bundle import LoopsBundle

        source = self._shipped_source()
        if entry is None:
            state = LoopsBundle.SHIPPED_FIRST
        else:
            state = LoopsBundle.LOCKED if entry.source == source else LoopsBundle.SHIPPED_AGAIN
        return self._row(Defaults.DEFAULT_MARKETPLACE_NAME, source, None, True, state, entry)

    def _declared_row(self, spec: MarketplaceSpec, entry: LockEntry | None) -> dict[str, object]:
        from vibey.cli.engine.services.loops_bundle import LoopsBundle

        if entry is None:
            state = LoopsBundle.NOT_LOCKED
        elif (entry.source, entry.ref) != (spec.source, spec.ref):
            state = LoopsBundle.STALE
        else:
            state = LoopsBundle.LOCKED
        return self._row(spec.name, spec.source, spec.ref, False, state, entry)

    @staticmethod
    def _row(
        name: str,
        source: str,
        ref: str | None,
        shipped: bool,
        state: str,
        entry: LockEntry | None,
    ) -> dict[str, object]:
        return {
            "name": name,
            "source": source,
            "ref": ref,
            "shipped": shipped,
            "state": state,
            "digest": entry.digest if entry is not None else None,
        }

    # -- plugins -------------------------------------------------------------------------------

    def plugin_add(self, spec: str) -> int:
        def change(raw: dict[str, object]) -> tuple[str, bool]:
            plugins = self._plugins(raw)
            if spec in plugins:
                return f"{spec} is already in [loops] plugins", False
            raw["plugins"] = [*plugins, spec]
            return f"added the plugin {spec}", True

        return self._guarded(lambda: self._change(change))

    def plugin_remove(self, name: str) -> int:
        from vibey.cli.engine.services.loops_bundle import LoopsBundle

        def change(raw: dict[str, object]) -> tuple[str, bool]:
            plugins = self._plugins(raw)
            kept = [entry for entry in plugins if entry.split("@")[0] != name]
            if len(kept) == len(plugins):
                raise _Stop(
                    LoopsBundle.EXIT_FAILED, f"{self._clean(name)} is not in [loops] plugins"
                )
            raw["plugins"] = kept
            return f"removed the plugin {name}", True

        return self._guarded(lambda: self._change(change))

    @staticmethod
    def _plugins(raw: dict[str, object]) -> list[str]:
        """`[loops] plugins` as written, or the research default written out."""
        if "plugins" not in raw:
            return [
                f"{name}@{Defaults.DEFAULT_MARKETPLACE_NAME}"
                for name in Defaults.DEFAULT_RESEARCH_PLUGINS
            ]
        return [str(entry) for entry in LoopsBundleCommands._rows(raw, "plugins")]

    # -- MCP servers ---------------------------------------------------------------------------

    def mcp_add(
        self,
        name: str,
        *,
        local: bool,
        remote: str | None,
        command: Sequence[str],
        env_allow: Sequence[str],
    ) -> int:
        from vibey.cli.engine.services.loops_bundle import LoopsBundle

        def change(raw: dict[str, object]) -> tuple[str, bool]:
            if local == (remote is not None):
                raise _Stop(
                    LoopsBundle.EXIT_USAGE,
                    "give exactly one of --local (the stdio command after --) or --remote URL",
                )
            if local and not command:
                raise _Stop(
                    LoopsBundle.EXIT_USAGE,
                    "--local needs the command after --: vibey loops mcp add NAME --local -- "
                    "CMD ARG...",
                )
            if remote is not None and command:
                raise _Stop(LoopsBundle.EXIT_USAGE, "--remote takes no command; give the URL alone")
            entry: dict[str, object] = {"name": name}
            if local:
                entry.update(trust="local", command=list(command))
            else:
                entry.update(trust="remote", url=remote)
            if env_allow:
                entry["env_allow"] = list(env_allow)
            raw["mcp_servers"] = [*self._rows(raw, "mcp_servers"), entry]
            return f"added the MCP server {name}", True

        return self._guarded(lambda: self._change(change))

    def mcp_list(self, *, as_json: bool) -> int:
        return self._guarded(lambda: self._mcp_list(as_json))

    def _mcp_list(self, as_json: bool) -> int:
        servers = self._bundle().mcp_servers
        if as_json:
            rows = [
                {
                    "name": server.name,
                    "trust": server.trust,
                    "command": list(server.command) if server.command is not None else None,
                    "url": server.url,
                    "env_allow": list(server.env_allow),
                }
                for server in servers
            ]
            self._echo(json.dumps({"mcp_servers": rows}, indent=2))
            return 0
        if not servers:
            self._echo("no MCP servers in [loops]; add one with `vibey loops mcp add`")
        for server in servers:
            target = shlex.join(server.command) if server.command else str(server.url)
            keeps = f"  keeps {', '.join(server.env_allow)}" if server.env_allow else ""
            self._echo(self._clean(f"{server.name}  {server.trust}  {target}{keeps}"))
        return 0

    # -- skills --------------------------------------------------------------------------------

    def skills_list(self, *, as_json: bool) -> int:
        return self._guarded(lambda: self._skills_list(as_json))

    def _skills_list(self, as_json: bool) -> int:
        from vibey.cli.engine.services.loops_bundle import LoopsBundle

        bundle = self._bundle()
        store = self._store(self._user_config())
        lock = self._locked(store)
        roots = store.roots(lock, [spec.name for spec in bundle.marketplaces])
        try:
            snapshot = self._resolver(store).resolve(bundle, lock, roots)
        except CapabilityResolutionError as exc:
            raise _Stop(LoopsBundle.EXIT_FAILED, self._clean(exc)) from exc
        try:
            self._print_skills(snapshot, Path(os.path.realpath(store.snapshots)), as_json)
        finally:
            self._discard(snapshot, store.snapshots)
        return 0

    def _print_skills(self, snapshot: CapabilitySnapshot, snapshots: Path, as_json: bool) -> None:
        from vibey.cli.engine.services.loops_bundle import LoopsBundle

        skills = snapshot.skills
        skipped = [(self._inside_run(path, snapshots), reason) for path, reason in skills.skipped]
        if as_json:
            document = {
                "digest": snapshot.digest,
                "skills": [
                    {"plugin": s.plugin, "name": s.name, "description": s.description}
                    for s in skills.skills
                ],
                "skipped": [{"path": path, "reason": reason} for path, reason in skipped],
            }
            self._echo(json.dumps(document, indent=2))
            return
        if not skills.skills:
            self._echo("no skills: [loops] enables no plugin that has one")
        for skill in skills.skills:
            description = self._text.clean(skill.description, LoopsBundle.DESCRIPTION_CHARS)
            self._echo(self._clean(f"{skill.plugin}  {skill.name}  {description}"))
        for path, reason in skipped:
            self._echo(self._clean(f"skipped {path}: {reason}"))

    @staticmethod
    def _inside_run(path: Path, snapshots: Path) -> str:
        """A snapshot path as the person can read it once the snapshot is gone: relative to its
        run folder (`<marketplace>/plugins/...`)."""
        real = Path(os.path.realpath(path))
        if real.is_relative_to(snapshots):
            return Path(*real.relative_to(snapshots).parts[1:]).as_posix()
        return str(path)

    @staticmethod
    def _discard(snapshot: CapabilitySnapshot, snapshots: Path) -> None:
        """Removes the run folder the listing's resolve made (`snapshot.folder`, which every
        resolve makes, even with no plugin enabled): no run will load it. Only a folder directly
        inside the snapshot folder is ever removed."""
        base = Path(os.path.realpath(snapshots))
        real = Path(os.path.realpath(snapshot.folder))
        if real.parent == base:
            shutil.rmtree(real, ignore_errors=True)

    # -- snapshots -----------------------------------------------------------------------------

    def snapshots_prune(self, older_than_days: int) -> int:
        from vibey.cli.engine.services.loops_bundle import LoopsBundle

        if older_than_days < 1:
            self._echo("--older-than-days must be at least 1 (a running run's snapshot is young)")
            return LoopsBundle.EXIT_USAGE
        store = self._store(self._user_config())
        report = self._pruner.prune(
            store.snapshots, older_than_seconds=older_than_days * LoopsBundle.DAY_SECONDS
        )
        self._echo(
            f"removed {len(report.removed)} run snapshot(s) older than {older_than_days} days "
            f"from {store.snapshots}"
        )
        for path, reason in report.refused:
            self._echo(self._clean(f"left {path}: {reason}"))
        return 0

    # -- shared --------------------------------------------------------------------------------

    def _change(self, change: Callable[[dict[str, object]], tuple[str, bool]]) -> int:
        """Reads the person's `[loops]` as written, checks it, applies `change`, checks the
        result with the bundle's own rule and writes it with the one table writer -- all while it
        holds a file lock beside the file (`SidecarLock`, a bounded wait), so two commands at
        once cannot lose a change."""
        from vibey.cli.engine.services.loops_bundle import LoopsBundle

        path = self._user_config()
        try:
            with self._config_lock.held(path):
                return self._changed(path, change)
        except LockError as exc:
            raise _Stop(LoopsBundle.EXIT_FAILED, f"vibey loops: {exc}") from exc
        except OSError as exc:  # the lock beside the file cannot be made
            raise ConfigError(str(path), f"cannot be locked for a change: {exc}") from exc

    def _changed(self, path: Path, change: Callable[[dict[str, object]], tuple[str, bool]]) -> int:
        from vibey.cli.engine.services.loops_bundle import LoopsBundle

        raw = dict(self._reader.read_table(path, LoopsBundle.TABLE) or {})
        try:
            BundleSpec.from_mapping(raw)
        except BundleError as exc:
            raise ConfigError(str(path), str(exc)) from exc
        message, changed = change(raw)
        try:
            BundleSpec.from_mapping(raw)
        except BundleError as exc:
            raise _Stop(LoopsBundle.EXIT_USAGE, f"[loops] would be refused: {exc}") from exc
        if changed:
            try:
                self._writer.write_table(path, LoopsBundle.TABLE, raw)
            except ConfigError as exc:
                self._echo(f"vibey loops: {exc}")
                self._echo(f"paste this as [loops] in {path} instead:")
                self._echo(self._writer.render_table(LoopsBundle.TABLE, raw))
                return LoopsBundle.EXIT_CONFIG
        self._echo(message)
        return 0

    @staticmethod
    def _rows(raw: dict[str, object], key: str) -> list[object]:
        """A list key of a `[loops]` the bundle rule has already accepted."""
        value = raw.get(key, [])
        return list(value) if isinstance(value, list) else []

    def _bundle(self) -> BundleSpecInterface:
        return self._settings.load(self._user_config(), None).bundle

    @staticmethod
    def _locked(store: MarketplaceStoreInterface) -> tuple[LockEntry, ...]:
        from vibey.cli.engine.services.loops_bundle import LoopsBundle

        try:
            return store.locked()
        except LockError as exc:
            raise _Stop(LoopsBundle.EXIT_FAILED, f"vibey loops: {exc}") from exc

    def _guarded(self, work: Callable[[], int]) -> int:
        from vibey.cli.engine.services.loops_bundle import LoopsBundle

        try:
            return work()
        except ConfigError as exc:
            self._echo(f"vibey loops: {exc}")
            return LoopsBundle.EXIT_CONFIG
        except _Stop as stop:
            self._echo(stop.message)
            return stop.code

    def _clean(self, text: object) -> str:
        from vibey.cli.engine.services.loops_bundle import LoopsBundle

        return self._text.clean(str(text), LoopsBundle.LINE_CHARS)
