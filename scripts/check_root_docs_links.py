# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The root front pages' links, checked: README.md carries none that is relative, and both link the canon (#852).

    python scripts/check_root_docs_links.py            # exit 1, listing each fault
    python scripts/check_root_docs_links.py --root .   # the tree to read

`pyproject.toml` declares `readme = "README.md"`, so PyPI renders that file as the project
page, on a domain that knows nothing of the repository's tree: a link such as
`](docs/guides/install.md)` resolves on GitHub and is a 404 on PyPI. The skills tenant
learned this in its own 1.0.0 (`src/vibey_tools/skills/tools/check_links.py`); this guard runs the
same rule against the repository root's README, which nothing else covers. The second rule is
sub-doctrine 7.b's "one click from anywhere": README.md and docs/index.md each name the
governing canon, `doctrines.md` and `constitution.md`.

`docs/index.md` is not scanned for relative links: the site build resolves each of them on
disk (`properdocs build --strict`), and mkdocs rewrites them for the published pages.

Every default is a flag. The class exists because the family's law puts code in classes with
an interface beside them (ADR-0016); the module's only function is the entry point.
"""

from __future__ import annotations

import argparse
import re
from collections.abc import Sequence
from pathlib import Path

DEFAULT_REPO_SLUG = "the-vibey-project/vibey"
DEFAULT_REF = "develop"
CANON_FILES = ("doctrines.md", "constitution.md")

_LINK = re.compile(r'(\[[^\]]*\]\()([^)\s]+)((?:\s+"[^"]*")?\))')
_ABSOLUTE = ("http://", "https://", "mailto:", "#")


class RootDocsLinkChecker:
    """Finds relative links in the README and canon links missing from the front pages."""

    def __init__(
        self, root: Path, repo_slug: str = DEFAULT_REPO_SLUG, ref: str = DEFAULT_REF
    ) -> None:
        self._root = root
        self._repo_slug = repo_slug
        self._ref = ref

    def relative_links(self, text: str) -> Sequence[str]:
        found: list[str] = []
        fenced = False
        for line in text.splitlines():
            if line.lstrip().startswith("```"):
                fenced = not fenced
                continue
            if fenced:
                continue
            found.extend(
                m.group(2) for m in _LINK.finditer(line) if not m.group(2).startswith(_ABSOLUTE)
            )
        return found

    def absolutize(self, text: str) -> str:
        def replace(match: re.Match[str]) -> str:
            prefix, target, suffix = match.group(1), match.group(2), match.group(3)
            if target.startswith(_ABSOLUTE):
                return match.group(0)
            path, sep, anchor = target.partition("#")
            bare = path.rstrip("/")
            full = self._root / bare
            if not full.exists():
                raise ValueError(f"{target!r} is linked but does not exist in the repository")
            kind = "tree" if full.is_dir() else "blob"
            url = f"https://github.com/{self._repo_slug}/{kind}/{self._ref}/{bare}"
            return f"{prefix}{url}{'#' + anchor if sep else ''}{suffix}"

        return _LINK.sub(replace, text)

    def problems(self) -> Sequence[str]:
        faults: list[str] = []
        readme = (self._root / "README.md").read_text(encoding="utf-8")
        faults.extend(
            f"README.md: relative link {t!r} 404s on PyPI" for t in self.relative_links(readme)
        )
        for name in ("README.md", "docs/index.md"):
            text = (self._root / name).read_text(encoding="utf-8")
            faults.extend(
                f"{name}: does not link {canon}" for canon in CANON_FILES if canon not in text
            )
        return faults


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point: print each fault and exit 1, or exit 0 when the front pages are clean."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--repo-slug", default=DEFAULT_REPO_SLUG)
    parser.add_argument("--ref", default=DEFAULT_REF)
    args = parser.parse_args(argv)
    faults = RootDocsLinkChecker(args.root, args.repo_slug, args.ref).problems()
    for fault in faults:
        print(fault)
    return 1 if faults else 0


if __name__ == "__main__":
    raise SystemExit(main())
