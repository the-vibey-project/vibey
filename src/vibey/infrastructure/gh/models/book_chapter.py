# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class BookChapter:
    title: str
    source: str  # docs-relative markdown path from the nav, e.g. "start/index.md"
    # The nav section headings enclosing this chapter, outermost first -- ("Architecture",
    # "Decision records") for an ADR. The contents groups chapters under them and the
    # print interior opens each group with a part page.
    sections: tuple[str, ...] = ()

    @property
    def depth(self) -> int:
        """The nav nesting level: how many section headings enclose this chapter.

        Derived rather than stored, so it cannot disagree with `sections`. It used to be
        a field capped at 1, which read a three-deep ADR entry as one level down and
        dropped the heading between.
        """
        return len(self.sections)

    @property
    def slug(self) -> str:
        return re.sub(r"[^a-z0-9]+", "-", self.source.removesuffix(".md").lower()).strip("-")

    @property
    def site_page(self) -> str:
        """The built page for this source, mirroring mkdocs' directory URLs.

        README.md is an index page exactly like index.md — mkdocs builds
        `adr/README.md` to `adr/index.html`, not `adr/README/index.html` —
        discovered when the third dogfooded deploy could not find the ADR chapter.
        """
        stem = self.source.removesuffix(".md")
        parts = stem.rsplit("/", 1)
        name = parts[-1]
        if name in ("index", "README"):
            prefix = parts[0] + "/" if len(parts) == 2 else ""
            return f"{prefix}index.html"
        return f"{stem}/index.html"
