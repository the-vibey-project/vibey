# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.gh.models.chunk_too_large import ChunkTooLarge
from vibey.infrastructure.gh.services.interfaces.added_hunk_splitter_interface import (
    AddedHunkSplitterInterface,
)


class AddedHunkSplitter(AddedHunkSplitterInterface):
    """Splits a hunk that only adds lines at line boundaries into consecutive pieces.

    The 3.1.0 promotion (head fa3b391703ff) gave no verdict: `scripts/minimum_specs.py` is a
    new file, so its whole content is one `@@ -0,0 +1,N @@` hunk of 136,308 characters with
    its header, larger than one part may carry, and a hunk is never cut -- so any pull
    request that adds a large file went to a human. A hunk with a context or a removed line
    is still never cut: its context says where a change sits, and a removal and the lines
    that replace it are judged together. A hunk of added lines only has neither. No line's
    meaning rests on a line of the hunk that a split could separate from it any more than
    it rests on the rest of the file, so it can be read in consecutive pieces.

    Each piece is a hunk of its own: the file's header before it, a synthesized header
    whose new-side range is the piece's own -- so a line number the model cites is the real
    one -- and a label saying which piece of how many it is, so the reviewer knows the file
    continues. A line too long for a part alone is refused, never cut inside.
    """

    def added_only(self, hunk: str) -> bool:
        return self._read(hunk) is not None

    def pieces(self, header: str, hunk: str, budget: int, where: str) -> list[str] | None:
        read = self._read(hunk)
        if read is None:
            return None
        old, start, section, units = read
        end = start + len(units) - 1
        # Every number a header can carry is at most `widest`, so a header written with it
        # everywhere is at least as long as any real one: the room left beside it is safe
        # for every piece, whichever piece and however many there turn out to be.
        widest = start + len(units)
        bound = self._header(
            old, (widest, widest, widest), section, (widest, widest), (widest,) * 2
        )
        room = budget - len(header) - len(bound)
        groups: list[list[str]] = [[]]
        used = 0
        for unit in units:
            if len(unit) > room:
                raise ChunkTooLarge(
                    f"one line of {where} ({len(unit)} characters) does not fit in one part"
                    f" beside its file and hunk headers ({budget} characters in all), and a"
                    " line is never cut",
                    whole=False,
                )
            if groups[-1] and used + len(unit) > room:
                groups.append([])
                used = 0
            groups[-1].append(unit)
            used += len(unit)
        built: list[str] = []
        first = start
        for index, group in enumerate(groups, 1):
            last = first + len(group) - 1
            lines = (first, len(group), last)
            head = self._header(old, lines, section, (index, len(groups)), (start, end))
            built.append(head + "".join(group))
            first = last + 1
        return built

    @staticmethod
    def _header(
        old: int,
        lines: tuple[int, int, int],
        section: str,
        piece: tuple[int, int],
        span: tuple[int, int],
    ) -> str:
        """One piece's hunk header: its own new-side range -- `lines` is its first line,
        how many, and its last -- after the hunk's old position, then the hunk's section
        heading, then the label: `piece` is which of how many, `span` the whole hunk's."""
        from vibey.infrastructure.gh.services.local_review import LocalReview

        first, size, last = lines
        label = LocalReview.PIECE_LABEL.format(
            index=piece[0], count=piece[1], first=first, last=last, start=span[0], end=span[1]
        )
        return f"@@ -{old},0 +{first},{size} @@{section}{label}\n"

    @staticmethod
    def _read(hunk: str) -> tuple[int, int, str, list[str]] | None:
        """`(old start, new start, section heading, lines)` for a hunk that only adds
        lines -- each added line with the `\\ No newline at end of file` marker after it,
        if any -- or None: a context or removed line, or a header that disagrees with the
        body, and the hunk is not split. Split on newlines only, never `splitlines`, which
        also breaks at a form feed inside a line and would miscount."""
        from vibey.infrastructure.gh.services.local_review import LocalReview

        head, newline, body = hunk.partition("\n")
        match = LocalReview._HUNK_RANGE.fullmatch(head.rstrip("\r"))
        if match is None or not newline:
            return None
        old, old_count, new, new_count, section = match.groups()
        rows = body.split("\n")
        units: list[str] = []
        for row in [line + "\n" for line in rows[:-1]] + ([rows[-1]] if rows[-1] else []):
            if row.startswith("+"):
                units.append(row)
            elif row.startswith("\\") and units:
                units[-1] += row
            else:
                return None
        added = int(new_count) if new_count is not None else 1
        old_lines = int(old_count) if old_count is not None else 1
        if old_lines != 0 or not units or len(units) != added:
            return None
        return int(old), int(new), section, units
