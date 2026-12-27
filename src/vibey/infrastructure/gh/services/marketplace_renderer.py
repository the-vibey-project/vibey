# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from pathlib import Path, PurePosixPath
from typing import Any

from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.models.marketplace import Marketplace
from vibey.infrastructure.gh.models.marketplace_error import MarketplaceError
from vibey.infrastructure.gh.services.interfaces.marketplace_renderer_interface import (
    MarketplaceRendererInterface,
)


class MarketplaceRenderer(MarketplaceRendererInterface):
    """Implements `MarketplaceRendererInterface` against the members on disk."""

    def build(self, cfg: GhConfig) -> dict[str, Any]:
        members = cfg.marketplace.members
        if not members:
            raise MarketplaceError("[marketplace] members is empty — nothing to render")
        plugins: list[dict[str, Any]] = []
        declared_by: dict[str, str] = {}
        recorded: list[dict[str, str]] = []
        owner: dict[str, Any] = {}
        for member in members:
            manifest = self._member(cfg, member)
            if manifest["name"] == cfg.marketplace.name:
                # Claude Code registers one marketplace per NAME per user, so a member
                # that answers to the root's name is not a duplicate entry -- it is the
                # same registration twice, and whichever is added second silently
                # replaces the first. The root is rendered from the members, so the
                # collision is between a thing and its own source.
                raise MarketplaceError(
                    f"{member}: member marketplace name {manifest['name']!r} collides "
                    "with the root marketplace name"
                )
            if not owner:
                owner = manifest["owner"]
            # The schema keeps a marketplace's version under `metadata`; older manifests
            # wrote it at the top level. Record whichever the member has, else nothing.
            version = manifest.get("metadata", {}).get("version") or manifest.get("version", "")
            recorded.append({"path": member, "name": manifest["name"], "version": str(version)})
            for entry in manifest["plugins"]:
                plugin = self._plugin(cfg, member, entry)
                name = plugin["name"]
                if name in declared_by:
                    raise MarketplaceError(
                        f"plugin {name!r} is declared by both {declared_by[name]} and {member}"
                    )
                declared_by[name] = member
                plugins.append(plugin)
        description = cfg.marketplace.description or (
            f"Every Claude Code plugin in this repository: {len(plugins)} plugin(s)"
            f" from {', '.join(members)}."
        )
        return {
            "$schema": Marketplace.SCHEMA_URL,
            "name": cfg.marketplace.name,
            "owner": owner,
            "metadata": {"description": description, "members": recorded},
            "plugins": plugins,
        }

    def build_packaged(self, cfg: GhConfig) -> dict[str, Any]:
        manifest = self.build(cfg)
        flattened: list[dict[str, Any]] = []
        folder_of: dict[str, str] = {}
        for plugin in manifest["plugins"]:
            source = plugin["source"]
            if not isinstance(source, str):
                # A remote source is fetched, never shipped, so it stays as it is.
                flattened.append(dict(plugin))
                continue
            folder = PurePosixPath(source).name
            if folder in folder_of:
                raise MarketplaceError(
                    f"plugins {folder_of[folder]!r} and {plugin['name']!r} both live in a"
                    f" folder named {folder!r}; a packaged marketplace holds one plugins/"
                    f"{folder}"
                )
            folder_of[folder] = plugin["name"]
            flattened.append({**plugin, "source": f"./plugins/{folder}"})
        return {**manifest, "plugins": flattened}

    def render(self, cfg: GhConfig) -> str:
        return self._dumps(self.build(cfg))

    def write(self, cfg: GhConfig) -> Path:
        target = cfg.root / Marketplace.MANIFEST_PATH
        target.parent.mkdir(parents=True, exist_ok=True)
        text = self.render(cfg)
        if cfg.marketplace.packaged:
            # Built before either file is written, so a refusal leaves both untouched.
            packaged_text = self._dumps(self.build_packaged(cfg))
            packaged = cfg.root / cfg.marketplace.packaged
            packaged.parent.mkdir(parents=True, exist_ok=True)
            packaged.write_text(packaged_text, encoding="utf-8")
        target.write_text(text, encoding="utf-8")
        return target

    def check(self, cfg: GhConfig) -> tuple[bool, str]:
        try:
            manifest = self.build(cfg)
            packaged = self.build_packaged(cfg) if cfg.marketplace.packaged else None
        except MarketplaceError as exc:
            return False, str(exc)
        target = cfg.root / Marketplace.MANIFEST_PATH
        if not target.is_file():
            return False, f"{Marketplace.MANIFEST_PATH} is missing — run `vibey-gh marketplace`"
        if target.read_text(encoding="utf-8") != self._dumps(manifest):
            return False, (
                f"{Marketplace.MANIFEST_PATH} is out of date with its members — run `vibey-gh marketplace`"
            )
        packaged_note = ""
        if packaged is not None:
            where = cfg.marketplace.packaged
            packaged_path = cfg.root / where
            if not packaged_path.is_file():
                return False, f"{where} is missing — run `vibey-gh marketplace`"
            if packaged_path.read_text(encoding="utf-8") != self._dumps(packaged):
                return False, (
                    f"{where} is out of date with its members — run `vibey-gh marketplace`"
                )
            packaged_note = f"; {where} is its packaged rendering"
        return True, (
            f"{Marketplace.MANIFEST_PATH} matches its {len(cfg.marketplace.members)} member(s):"
            f" {len(manifest['plugins'])} plugin(s) as {manifest['name']!r}{packaged_note}"
        )

    @staticmethod
    def _dumps(manifest: dict[str, Any]) -> str:
        return json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"

    @staticmethod
    def _member(cfg: GhConfig, member: str) -> dict[str, Any]:
        """A member's own manifest, validated to the shape the root can be built from."""
        path = cfg.root / member / Marketplace.MANIFEST_PATH
        where = f"{member}/{Marketplace.MANIFEST_PATH}"
        if not path.is_file():
            raise MarketplaceError(f"{where} is missing")
        try:
            manifest = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise MarketplaceError(f"{where} is invalid JSON: {exc}") from exc
        if not isinstance(manifest, dict) or not isinstance(manifest.get("name"), str):
            raise MarketplaceError(f"{where} has no name")
        owner = manifest.get("owner")
        if not isinstance(owner, dict) or not owner.get("name"):
            raise MarketplaceError(f"{where} declares no owner")
        plugins = manifest.get("plugins")
        if not isinstance(plugins, list) or not plugins:
            raise MarketplaceError(f"{where} has no plugins")
        return manifest

    @staticmethod
    def _plugin(cfg: GhConfig, member: str, entry: Any) -> dict[str, Any]:
        """One plugin entry, its `./` source re-rooted from the member to the repository.

        A source that is not a string is a remote one (a `github`/`url` object); it is not
        relative to the member and passes through untouched.
        """
        if not isinstance(entry, dict) or not isinstance(entry.get("name"), str):
            raise MarketplaceError(f"{member}: a plugin entry has no name")
        name = entry["name"]
        if "source" not in entry:
            raise MarketplaceError(f"{member}: plugin {name!r} has no source")
        source = entry["source"]
        if not isinstance(source, str):
            return dict(entry)
        if not source.startswith("./") or "\\" in source or ".." in PurePosixPath(source).parts:
            raise MarketplaceError(
                f"{member}: plugin {name!r} source must be a ./-relative path inside the"
                f" member: {source!r}"
            )
        relative = PurePosixPath(member) / source[2:]
        rewritten = f"./{relative.as_posix()}"
        if not (cfg.root / relative / ".claude-plugin/plugin.json").is_file():
            raise MarketplaceError(
                f"{member}: plugin {name!r} has no .claude-plugin/plugin.json at {rewritten}"
            )
        return {**entry, "source": rewritten}
