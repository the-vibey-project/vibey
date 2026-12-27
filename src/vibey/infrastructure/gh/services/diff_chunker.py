# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import itertools

from vibey.infrastructure.gh.models.chunk_too_large import ChunkTooLarge
from vibey.infrastructure.gh.models.diff_part import DiffPart
from vibey.infrastructure.gh.services.interfaces.added_hunk_splitter_interface import (
    AddedHunkSplitterInterface,
)
from vibey.infrastructure.gh.services.interfaces.diff_chunker_interface import DiffChunkerInterface


class DiffChunker(DiffChunkerInterface):
    """Splits a unified diff into parts a model can review whole, by file and then by hunk.

    Never by line inside a hunk a reviewer judges as a whole: its context lines are what
    say where a change sits. A file too large for one chunk is split between its hunks, its
    header repeated before each run so every part still names the file it is about. A single
    hunk too large for a chunk is refused, never cut -- unless it only adds lines and
    `split_added_hunks` is on (the default), when `AddedHunkSplitter` splits it between
    lines into labelled pieces, each a part of the review like any other.
    """

    def __init__(
        self,
        *,
        split_added_hunks: bool = True,
        splitter: AddedHunkSplitterInterface | None = None,
    ) -> None:
        from vibey.infrastructure.gh.services.local_review import LocalReview

        self._split_added_hunks = split_added_hunks
        self._splitter = splitter or LocalReview.added_hunk_splitter()

    @property
    def split_added_hunks(self) -> bool:
        return self._split_added_hunks

    def sections(self, diff: str) -> list[tuple[str, str]]:
        from vibey.infrastructure.gh.services.local_review import LocalReview

        lines = diff.splitlines(keepends=True)
        starts = [
            index for index, line in enumerate(lines) if line.startswith(LocalReview._FILE_HEADER)
        ]
        if not starts:
            return [("", diff)]
        bounds = [0, *starts[1:], len(lines)]
        return [
            (self._path(lines[start]), "".join(lines[begin:end]))
            for start, begin, end in zip(starts, bounds, bounds[1:], strict=False)
        ]

    @staticmethod
    def _path(header: str) -> str:
        # `diff --git a/<path> b/<path>`: the new path, after the last " b/".
        from vibey.infrastructure.gh.services.local_review import LocalReview

        _, marker, after = header.rstrip("\n").rpartition(" b/")
        return after if marker else header[len(LocalReview._FILE_HEADER) :].strip()

    def parts(self, diff: str, budget: int) -> list[DiffPart]:
        from vibey.infrastructure.gh.services.local_review import LocalReview

        sections = self.sections(diff)
        found: list[DiffPart] = []
        for path, text in sections:
            paths = (path,) if path else ()
            if len(text) <= budget:
                found.append(DiffPart(text, paths))
                continue
            lines = text.splitlines(keepends=True)
            hunks = [
                index
                for index, line in enumerate(lines)
                if line.startswith(LocalReview._HUNK_HEADER)
            ]
            where = path or "the diff"
            if not hunks:
                raise ChunkTooLarge(
                    f"{where} ({len(text)} characters) has no hunk boundary to split at and is"
                    f" larger than one part may carry ({budget} characters)",
                    whole=len(sections) == 1,
                )
            header = "".join(lines[: hunks[0]])
            bounds = [*hunks, len(lines)]
            run = ""
            split: tuple[str, ...] = ()
            for begin, end in itertools.pairwise(bounds):
                hunk = "".join(lines[begin:end])
                pieces, cut = [hunk], len(header) + len(hunk) > budget
                if cut:
                    pieces = self._pieces(header, hunk, budget, where)
                for piece in pieces:
                    if run and len(header) + len(run) + len(piece) > budget:
                        found.append(DiffPart(header + run, paths, split))
                        run, split = "", ()
                    run += piece
                    if cut:
                        split = (where,)
            found.append(DiffPart(header + run, paths, split))
        return found

    def _pieces(self, header: str, hunk: str, budget: int, where: str) -> list[str]:
        """A hunk too large for one part as the pieces it can be reviewed in, each fitting
        beside `header`; refused -- never cut -- unless it only adds lines and splitting is on."""
        pieces = (
            self._splitter.pieces(header, hunk, budget, where) if self._split_added_hunks else None
        )
        if pieces is None:
            raise ChunkTooLarge(
                f"one hunk of {where} ({len(header) + len(hunk)} characters with its"
                f" file header) is larger than one part may carry ({budget}"
                " characters), and a hunk is never cut",
                whole=False,
            )
        return pieces

    def chunks(self, diff: str, budget: int) -> list[DiffPart]:
        packed: list[DiffPart] = []
        for part in self.parts(diff, budget):
            if packed and len(packed[-1].text) + len(part.text) <= budget:
                last = packed[-1]
                paths = last.paths + tuple(path for path in part.paths if path not in last.paths)
                split = last.split + tuple(path for path in part.split if path not in last.split)
                packed[-1] = DiffPart(last.text + part.text, paths, split)
            else:
                packed.append(part)
        return packed
