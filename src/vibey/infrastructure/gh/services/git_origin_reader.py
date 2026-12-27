# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import configparser
from pathlib import Path
from urllib.parse import urlparse

from vibey.infrastructure.gh.services.interfaces.git_origin_reader_interface import (
    GitOriginReaderInterface,
)
from vibey.infrastructure.gh.services.interfaces.text_file_reader_interface import (
    TextFileReaderInterface,
)
from vibey.infrastructure.gh.services.text_file_reader import TextFileReader


class GitOriginReader(GitOriginReaderInterface):
    """Finds `origin` in git's own config file, for a caller that promises to run nothing."""

    def __init__(self, reader: TextFileReaderInterface | None = None) -> None:
        self._reader = reader or TextFileReader()

    def origin_url(self, root: Path) -> str:
        try:
            config = self._config(root)
            text = None if config is None else self._reader.read(str(config))
            if text is None:
                return ""
            parser = configparser.ConfigParser(
                strict=False, interpolation=None, allow_no_value=True
            )
            parser.read_string(text)
        except (configparser.Error, UnicodeDecodeError):
            return ""
        return (parser.get('remote "origin"', "url", fallback=None) or "").strip()

    def host_of(self, url: str) -> str:
        if "://" in url:
            return urlparse(url).hostname or ""
        # scp form, `[user@]host:path`; a slash before the colon makes it a local path.
        authority, colon, _ = url.partition(":")
        if not colon or "/" in authority:
            return ""
        return authority.rpartition("@")[2].lower()

    def _config(self, root: Path) -> Path | None:
        """The config file of the nearest `.git` at or above `root`."""
        here = root.resolve()
        holder = next((p for p in (here, *here.parents) if (p / ".git").exists()), None)
        if holder is None:
            return None
        entry = holder / ".git"
        if entry.is_dir():
            return entry / "config"
        first = (self._reader.read(str(entry)) or "").partition("\n")[0]
        if not first.startswith("gitdir:"):
            return None
        gitdir = holder / first.removeprefix("gitdir:").strip()
        common = self._reader.read(str(gitdir / "commondir"))
        return (gitdir if common is None else gitdir / common.strip()).resolve() / "config"
