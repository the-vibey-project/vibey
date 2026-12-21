# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping
from pathlib import Path

from vibey.infrastructure.gh.models.channel_error import ChannelError
from vibey.infrastructure.gh.services.channel import Channel
from vibey.infrastructure.gh.services.channel_registry import ChannelRegistry
from vibey.infrastructure.gh.services.interfaces.channel_renderer_interface import (
    ChannelRendererInterface,
)


class ChannelRenderer(ChannelRendererInterface):
    def digests(self, artifacts: Path) -> dict[str, str]:
        if not artifacts.is_dir():
            return {}
        result: dict[str, str] = {}
        for file in sorted(artifacts.iterdir()):
            if file.is_file():
                digest = hashlib.sha256()
                with file.open("rb") as handle:
                    for chunk in iter(lambda: handle.read(1 << 20), b""):
                        digest.update(chunk)
                result[file.name] = digest.hexdigest()
        return result

    def render_text(
        self,
        text: str,
        *,
        registry: ChannelRegistry,
        channel: Channel,
        version: str,
        digests: Mapping[str, str],
        source: str = "<text>",
    ) -> str:
        from vibey.infrastructure.gh.services.channels import Channels

        simple = {
            "VERSION": version,
            "GOVERNANCE_URL": registry.governance_url,
            "EXCLUDES": channel.excludes,
            "RELEASE_URL": registry.release_url.replace("{version}", version),
            "RELEASE_TAG": registry.release_tag.replace("{version}", version),
        }

        def replace(match: re.Match[str]) -> str:
            token, argument = match.group(1), match.group(2)
            if token == "SHA256" and argument is not None:
                name = argument.replace("{version}", version)
                if name not in digests:
                    raise ChannelError(f"{source}: no release artifact named {name}")
                return digests[name]
            if argument is None and token in simple:
                return simple[token]
            raise ChannelError(f"{source}: unknown token @{match.group(0)[1:-1]}@")

        return Channels._TOKEN.sub(replace, text)

    def render_channel(
        self,
        registry: ChannelRegistry,
        channel: Channel,
        *,
        version: str,
        artifacts: Path,
        root: Path,
        out: Path,
    ) -> tuple[Path, ...]:
        digests = self.digests(artifacts)
        written: list[Path] = []
        for destination, template in channel.files:
            source = root / template
            if not source.resolve().is_relative_to(root.resolve()):
                raise ChannelError(f"{template}: template escapes the root directory")
            if not source.is_file():
                raise ChannelError(f"{template}: template not found")
            target = out / destination.replace("{version}", version)
            if not target.resolve().is_relative_to(out.resolve()):
                raise ChannelError(f"{destination}: destination escapes the output directory")
            text = self.render_text(
                source.read_text(encoding="utf-8"),
                registry=registry,
                channel=channel,
                version=version,
                digests=digests,
                source=template,
            )
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
            written.append(target)
        return tuple(written)
