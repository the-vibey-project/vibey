# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import difflib
import hashlib
import subprocess
import tomllib
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.models.built_case import BuiltCase
from vibey.infrastructure.gh.models.canary_case import CanaryCase
from vibey.infrastructure.gh.models.canary_edit import CanaryEdit
from vibey.infrastructure.gh.models.corpus import Corpus
from vibey.infrastructure.gh.models.defect_class import DefectClass
from vibey.infrastructure.gh.models.review_canary_interface_support import (
    ReviewCanaryInterfaceSupport,
)
from vibey.infrastructure.gh.services.interfaces.corpus_loader_interface import (
    CorpusLoaderInterface,
)


class CorpusLoader(CorpusLoaderInterface):
    """Implements `CorpusLoaderInterface`: reads the corpus, and builds each case from the
    file at the pin read with `git show` in `root`."""

    def __init__(
        self,
        root: Path,
        *,
        run: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
    ) -> None:
        self._root = root
        self._run = run
        self._files: dict[tuple[str, str], str] = {}

    def load(self, path: Path) -> Corpus:
        from vibey.infrastructure.gh.services.review_canary import ReviewCanary

        raw = path.read_bytes()
        data = tomllib.loads(raw.decode("utf-8"))
        problems: list[str] = []
        if data.get("schema") != ReviewCanary.CORPUS_SCHEMA:
            problems.append(f"schema is {data.get('schema')!r}, not {ReviewCanary.CORPUS_SCHEMA!r}")
        pin = data.get("pin")
        if not isinstance(pin, str) or not ReviewCanary._SHA.fullmatch(pin):
            problems.append("pin must be a full 40-character commit")
        classes = {
            name: self._defect_class(name, table, problems)
            for name, table in dict(data.get("classes") or {}).items()
        }
        cases: list[CanaryCase] = []
        seen: set[str] = set()
        for number, table in enumerate(data.get("cases") or [], 1):
            case = self._case(number, table, classes, problems)
            if case.id in seen:
                problems.append(f"case {case.id}: the id is used twice")
            seen.add(case.id)
            cases.append(case)
        if not cases:
            problems.append("there are no cases")
        if problems:
            raise ValueError(f"{path} is not a review-canary corpus: " + "; ".join(problems))
        return Corpus(
            schema=ReviewCanary.CORPUS_SCHEMA,
            pin=str(pin),
            classes=classes,
            cases=tuple(cases),
            digest=hashlib.sha256(raw).hexdigest(),
        )

    @staticmethod
    def _defect_class(name: str, table: Any, problems: list[str]) -> DefectClass:
        from vibey.infrastructure.gh.services.review_canary import ReviewCanary

        keywords = table.get("keywords") if isinstance(table, dict) else None
        if not ReviewCanary._ID.fullmatch(name.replace("_", "-")):
            problems.append(f"class {name!r}: a name is lower-case letters, digits and _")
        if (
            not isinstance(keywords, list)
            or not keywords
            or not all(isinstance(word, str) and word.strip() for word in keywords)
        ):
            problems.append(f"class {name}: keywords must be a non-empty list of words")
            keywords = []
        summary = table.get("summary", "") if isinstance(table, dict) else ""
        return DefectClass(name, str(summary), tuple(str(word) for word in keywords))

    @staticmethod
    def _case(
        number: int, table: Any, classes: Mapping[str, DefectClass], problems: list[str]
    ) -> CanaryCase:
        from vibey.infrastructure.gh.services.review_canary import ReviewCanary

        table = table if isinstance(table, dict) else {}
        case_id = str(table.get("id", f"#{number}"))
        said = f"case {case_id}"
        if not ReviewCanary._ID.fullmatch(case_id):
            problems.append(f"{said}: an id is lower-case letters, digits and -")
        kind = table.get("kind")
        if kind not in (ReviewCanaryInterfaceSupport.DEFECT, ReviewCanaryInterfaceSupport.CONTROL):
            problems.append(
                f"{said}: kind must be {ReviewCanaryInterfaceSupport.DEFECT!r} or {ReviewCanaryInterfaceSupport.CONTROL!r}"
            )
        path = str(table.get("path", ""))
        if not path or path.startswith(("/", "~")) or ".." in Path(path).parts:
            problems.append(f"{said}: path must be repository-relative")
        if not str(table.get("how", "")).strip():
            problems.append(f"{said}: how it was built must be said")
        edits: list[CanaryEdit] = []
        for edit in table.get("edits") or []:
            edit = edit if isinstance(edit, dict) else {}
            find, replace = edit.get("find"), edit.get("replace")
            if not isinstance(find, str) or not find or not isinstance(replace, str):
                problems.append(f"{said}: every edit has a find and a replace")
                continue
            if find == replace:
                problems.append(f"{said}: an edit changes nothing")
            edits.append(CanaryEdit(find, replace, str(edit.get("planted", ""))))
        if not edits:
            problems.append(f"{said}: there are no edits")
        planted = [edit for edit in edits if edit.planted]
        anchors = table.get("anchors") or []
        defect_class = str(table.get("class", ""))
        if kind == ReviewCanaryInterfaceSupport.DEFECT:
            if defect_class not in classes:
                problems.append(f"{said}: class {defect_class!r} is not declared")
            if len(planted) != 1:
                problems.append(f"{said}: exactly one edit carries `planted`")
            elif planted[0].planted not in planted[0].replace:
                problems.append(f"{said}: `planted` is not in its edit's replacement")
            if (
                not isinstance(anchors, list)
                or not anchors
                or not all(isinstance(anchor, str) and anchor for anchor in anchors)
            ):
                problems.append(f"{said}: a defect names at least one anchor")
                anchors = []
        elif defect_class or anchors or planted:
            problems.append(f"{said}: a control has no class, anchors or planted text")
        return CanaryCase(
            id=case_id,
            kind=str(kind),
            path=path,
            how=str(table.get("how", "")),
            edits=tuple(edits),
            defect_class=defect_class,
            anchors=tuple(str(anchor) for anchor in anchors),
        )

    def _show(self, pin: str, path: str) -> str:
        key = (pin, path)
        if key not in self._files:
            done = self._run(  # nosec B603 B607 - a fixed argv, never a shell
                ["git", "-C", str(self._root), "show", f"{pin}:{path}"],
                capture_output=True,
                text=True,
                check=False,
            )
            if done.returncode:
                raise ValueError(f"git show {pin}:{path}: {done.stderr.strip()}")
            self._files[key] = done.stdout
        return self._files[key]

    def build(self, corpus: Corpus, case: CanaryCase) -> BuiltCase:
        before = self._show(corpus.pin, case.path)
        after = before
        for edit in case.edits:
            found = after.count(edit.find)
            if found != 1:
                raise ValueError(
                    f"case {case.id}: an edit's find occurs {found} times in {case.path}, not once"
                )
            after = after.replace(edit.find, edit.replace, 1)
        lines = None
        for edit in case.edits:
            if edit.planted:
                if after.count(edit.replace) != 1:
                    raise ValueError(
                        f"case {case.id}: the planted edit's replacement is not unique in the"
                        " post-change text, so its lines are ambiguous"
                    )
                offset = after.index(edit.replace) + edit.replace.index(edit.planted)
                start = after.count("\n", 0, offset) + 1
                lines = (start, start + edit.planted.count("\n"))
        return BuiltCase(case, before, after, self.diff(case.path, before, after), lines)

    def problems(
        self, corpus: Corpus, *, min_defects: int, min_classes: int, min_controls: int
    ) -> list[str]:
        found: list[str] = []
        defects, controls = corpus.defects, corpus.controls
        used = {case.defect_class for case in defects}
        if len(defects) < min_defects:
            found.append(f"{len(defects)} defects, fewer than min_defects ({min_defects})")
        if len(used) < min_classes:
            found.append(f"{len(used)} defect classes, fewer than min_classes ({min_classes})")
        if len(controls) < min_controls:
            found.append(f"{len(controls)} controls, fewer than min_controls ({min_controls})")
        for case in corpus.cases:
            try:
                self.build(corpus, case)
            except ValueError as exc:
                found.append(str(exc))
        return found

    def diff(self, path: str, before: str, after: str) -> str:
        body = "".join(
            difflib.unified_diff(
                before.splitlines(keepends=True),
                after.splitlines(keepends=True),
                f"a/{path}",
                f"b/{path}",
                n=3,
            )
        )
        return f"diff --git a/{path} b/{path}\n{body}"
