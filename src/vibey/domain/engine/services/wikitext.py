# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Wikitext to plain text, well enough to quote and to search."""

import html
import re
from typing import Final

from vibey.domain.engine.services.interfaces.wikitext_interface import WikitextInterface


class Wikitext(WikitextInterface):
    """Declared by `WikitextInterface`."""

    # Removed whole, innermost first, until nothing changes: templates and tables nest.
    _NESTED: Final = (
        re.compile(r"\{\{[^{}]*\}\}"),
        re.compile(r"\{\|(?:(?!\{\|).)*?\|\}", re.DOTALL),
    )

    # A link keeps its label. A file or category is left for `_MEDIA`, after the links inside
    # its caption are resolved.
    _LINK: Final = re.compile(r"\[\[(?!(?:File|Image|Category):)(?:[^\[\]|]*\|)?([^\[\]|]*)\]\]")

    _MEDIA: Final = re.compile(r"\[\[(?:File|Image|Category):[^\[\]]*\]\]")

    _RULES: Final = (
        (re.compile(r"<!--.*?-->", re.DOTALL), ""),
        (re.compile(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", re.DOTALL | re.IGNORECASE), ""),
    )

    _AFTER: Final = (
        (re.compile(r"\[https?://[^\s\]]+ ?([^\]]*)\]"), r"\1"),
        (re.compile(r"</?[a-zA-Z][^>]*>"), ""),
        (re.compile(r"'{2,}"), ""),
        (re.compile(r"^=+\s*(.*?)\s*=+\s*$", re.MULTILINE), r"\1"),
        (re.compile(r"[ \t]+"), " "),
        (re.compile(r"\n\s*\n+"), "\n\n"),
    )

    def plain(self, wikitext: str) -> str:
        text = wikitext
        for pattern, replacement in self._RULES:
            text = pattern.sub(replacement, text)
        for pattern in self._NESTED:
            removed = 1
            while removed:
                text, removed = pattern.subn("", text)
        replaced = 1
        while replaced:
            text, links = self._LINK.subn(r"\1", text)
            text, media = self._MEDIA.subn("", text)
            replaced = links + media
        for pattern, replacement in self._AFTER:
            text = pattern.sub(replacement, text)
        return html.unescape(text).strip()
