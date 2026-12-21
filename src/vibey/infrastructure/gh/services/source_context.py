# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import pathlib
from collections.abc import Mapping, Sequence

from vibey.infrastructure.gh.services.interfaces.source_context_interface import (
    SourceContextInterface,
)


class SourceContext(SourceContextInterface):
    """The full post-change text of the files a diff changes, handed over as reference.

    Its own channel, apart from the documents: the documents are what a whole review JUDGES
    the documentation contract against, and a document cut or left out makes that verdict
    partial. A source is only what the diff's lines refer to -- the import a hunk relies on,
    the definition it calls -- so it is shown with rules saying so, gives way before the
    documents and the diff, and a source cut or left out is named to the model and in the
    verdict but never makes a verdict partial. Without sources, nothing here is said.
    """

    def files(self, directory: pathlib.Path) -> dict[str, str]:
        if not directory.is_dir():
            return {}
        found: dict[str, str] = {}
        for path in sorted(directory.rglob("*")):
            # Never followed, as with the documents: a link out of the directory could hand
            # the model a file from the runner itself.
            if path.is_symlink() or not path.is_file():
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            # A binary file fetched past the workflow's patterns is no reference at all.
            if "\x00" in text:
                continue
            found[path.relative_to(directory).as_posix()] = text
        return found

    def select(self, sources: Mapping[str, str], paths: Sequence[str]) -> dict[str, str]:
        return {path: sources[path] for path in dict.fromkeys(paths) if path in sources}

    def rules(self) -> str:
        from vibey.infrastructure.gh.services.local_review import LocalReview

        return LocalReview.SOURCE_RULES

    def cut_note(self, cut: Sequence[str], dropped: Sequence[str]) -> str:
        from vibey.infrastructure.gh.services.local_review import LocalReview

        said = [f"cut short: {', '.join(cut)}"] if cut else []
        said += [f"left out entirely: {', '.join(dropped)}"] if dropped else []
        return LocalReview.SOURCES_CUT_NOTE.format(what="; ".join(said)) if said else ""

    def block(
        self,
        sources: Mapping[str, str],
        cut: Sequence[str] = (),
        dropped: Sequence[str] = (),
    ) -> str:
        from vibey.infrastructure.gh.services.local_review import LocalReview

        text = ""
        if sources:
            framed = [
                LocalReview.SOURCE_FRAME.format(name=name, text=body)
                for name, body in sources.items()
            ]
            text = LocalReview.SOURCES_OPEN + "\n".join(framed) + LocalReview.SOURCES_CLOSE
        return text + self.cut_note(cut, dropped)

    def overhead(self, names: Sequence[str]) -> int:
        # The note counted at its longest -- every source named as both cut and left out --
        # because which of them it names is only known after trimming.
        from vibey.infrastructure.gh.services.local_review import LocalReview

        return (
            len(self.rules())
            + len(LocalReview.SOURCES_OPEN)
            + len(LocalReview.SOURCES_CLOSE)
            + len(self.cut_note(names, names))
        )

    def changed(self, diff: str) -> dict[str, list[tuple[int, int]]]:
        from vibey.infrastructure.gh.services.diff_chunker import DiffChunker
        from vibey.infrastructure.gh.services.local_review import LocalReview

        found: dict[str, list[tuple[int, int]]] = {}
        path = ""
        for line in diff.split("\n"):
            if line.startswith(LocalReview._FILE_HEADER):
                path = DiffChunker._path(line)
                continue
            match = LocalReview._HUNK_RANGE.match(line.rstrip("\r")) if path else None
            if match is not None:
                start = int(match.group(3))
                count = int(match.group(4)) if match.group(4) is not None else 1
                found.setdefault(path, []).append((start, start + max(count, 1) - 1))
        return found

    def excerpt(self, text: str, changed: Sequence[tuple[int, int]], room: int) -> str:
        from vibey.infrastructure.gh.services.local_review import LocalReview

        lines = text.split("\n")

        def render(pad: int) -> str:
            # The first `pad` lines -- where the imports are -- and `pad` lines either side
            # of every changed range, each run of lines left out marked with its numbers.
            keep = set(range(min(pad, len(lines))))
            for start, end in changed:
                keep.update(range(max(start - 1 - pad, 0), min(end + pad, len(lines))))
            out: list[str] = []
            gap: int | None = None
            for index, line in enumerate(lines):
                if index in keep:
                    if gap is not None:
                        out.append(LocalReview.SOURCE_GAP.format(first=gap + 1, last=index))
                        gap = None
                    out.append(line)
                elif gap is None:
                    gap = index
            if gap is not None:
                out.append(LocalReview.SOURCE_GAP.format(first=gap + 1, last=len(lines)))
            return "\n".join(out)

        shown = render(0)
        if len(shown) > room:
            # Not even the changed lines fit: the start of that, cut at a line boundary so
            # the model never reads half a line as if it were the code.
            head = shown[:room]
            line = head.rfind("\n")
            return head[:line] if line > 0 else head
        # The widest margin that fits. Near-monotonic -- a marker can outweigh the short
        # line it replaces -- so every margin taken is one that was measured to fit.
        low, high = 0, len(lines)
        while low < high:
            middle = (low + high + 1) // 2
            wider = render(middle)
            if len(wider) <= room:
                low, shown = middle, wider
            else:
                high = middle - 1
        return shown

    def trim(
        self,
        sources: Mapping[str, str],
        budget: int,
        changed: Mapping[str, Sequence[tuple[int, int]]] | None = None,
    ) -> tuple[dict[str, str], list[str], list[str]]:
        # Shared, never first come first served: a long CHANGELOG listed first once took the
        # whole budget and left out the code the diff changed. The smallest are kept whole,
        # and what is left is split evenly among the rest, each shown as its head and the
        # lines around its changes.
        from vibey.infrastructure.gh.services.local_review import LocalReview

        def cost(name: str, text: str) -> int:
            # Each source costs its frame and the newline joining it to the next.
            return len(LocalReview.SOURCE_FRAME.format(name=name, text=text)) + 1

        fitted: dict[str, str] = {}
        cut: list[str] = []
        order = sorted(sources, key=lambda name: cost(name, sources[name]))
        for left, name in zip(range(len(order), 0, -1), order, strict=True):
            share = budget // left
            text = sources[name]
            if cost(name, text) > share:
                room = share - cost(name, "")
                text = self.excerpt(text, (changed or {}).get(name, ()), room) if room > 0 else ""
                if not text:
                    continue
                cut.append(name)
            fitted[name] = text
            budget -= cost(name, text)
        # Shown, and named, in the order they were given: the diff's.
        kept = {name: fitted[name] for name in sources if name in fitted}
        return (
            kept,
            [name for name in sources if name in cut],
            [name for name in sources if name not in fitted],
        )

    def evidence(
        self,
        shown: Sequence[str],
        cut: Sequence[str] = (),
        dropped: Sequence[str] = (),
    ) -> str:
        from vibey.infrastructure.gh.services.local_review import LocalReview

        named = [f"{name} (cut to fit)" if name in cut else name for name in shown]
        left_out = [name for name in dropped if name not in shown]
        if not named and not left_out:
            return ""
        what = ", ".join(named) if named else "none of them"
        if left_out:
            what += "; not shown, to fit the model's window: " + ", ".join(left_out)
        return LocalReview.SOURCES_NOTICE.format(what=what)
