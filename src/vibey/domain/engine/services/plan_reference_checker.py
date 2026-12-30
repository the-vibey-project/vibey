# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import posixpath
import shlex
from collections.abc import Callable, Iterator, Mapping, Sequence

from vibey.domain.engine.models.file_reference import FileReference
from vibey.domain.engine.models.reference_use import ReferenceUse
from vibey.domain.engine.models.unresolved_reference import UnresolvedReference
from vibey.domain.engine.services.interfaces.plan_reference_checker_interface import (
    PlanReferenceCheckerInterface,
)
from vibey.domain.engine.services.interfaces.referencing_item_interface import (
    ReferencingItemInterface,
)


class PlanReferenceChecker(PlanReferenceCheckerInterface):
    """Finds the files a plan's verification executes or reads that nothing provides.

    Pure and stateless: the plan and an existence predicate over checkout-relative
    paths in, the unresolved references out. The predicate is the only view of the
    checkout, so this never touches a filesystem itself.
    """

    def references(self, command: str) -> tuple[FileReference, ...]:
        found: list[FileReference] = []
        for words, reads, writes in self._segments(command):
            found.extend(FileReference(path, ReferenceUse.READS) for path in reads)
            found.extend(self._operands(words))
            found.extend(FileReference(path, ReferenceUse.CREATES) for path in writes)
        return tuple(found)

    def unresolved(
        self,
        items: Sequence[ReferencingItemInterface],
        *,
        exists: Callable[[str], bool],
        directory: str | Callable[[str], str] = "",
    ) -> tuple[UnresolvedReference, ...]:
        by_id = {item.item_id: item for item in items}
        missing: list[UnresolvedReference] = []
        for item in items:
            declared = self._declared(item, by_id)
            written: set[str] = set()
            for command in item.verification.commands:
                for reference in self._references_from(command, directory):
                    if reference.use is ReferenceUse.CREATES:
                        written.add(reference.path)
                        continue
                    provided = (
                        reference.path in written
                        or self._declares(declared, reference.path)
                        or exists(reference.path)
                    )
                    if not provided:
                        missing.append(
                            UnresolvedReference(
                                item.item_id, reference.path, reference.use, command
                            )
                        )
        return tuple(missing)

    def unwritten(
        self,
        commands: Sequence[str],
        declared: Sequence[str],
        *,
        exists: Callable[[str], bool],
        directory: str | Callable[[str], str] = "",
    ) -> tuple[str, ...]:
        """The files `commands` run or read that the item said it would write (they are,
        or sit under, one of `declared`) and that are still not there. A path the item
        never declared is left to the command itself: it may be a build's output."""
        hints = frozenset(path for hint in declared if (path := self._path(hint)))
        return tuple(
            dict.fromkeys(
                reference.path
                for command in commands
                for reference in self._references_from(command, directory)
                if reference.use is not ReferenceUse.CREATES
                and self._declares(hints, reference.path)
                and not exists(reference.path)
            )
        )

    def violations(
        self,
        items: Sequence[ReferencingItemInterface],
        *,
        exists: Callable[[str], bool],
        directory: str | Callable[[str], str] = "",
    ) -> tuple[str, ...]:
        grouped: dict[str, list[UnresolvedReference]] = {}
        for reference in self.unresolved(items, exists=exists, directory=directory):
            grouped.setdefault(reference.item_id, []).append(reference)
        return self._missing_messages(grouped) + self._pytest_messages(items)

    def program_words(self, words: list[str]) -> list[str]:
        """The command itself: leading assignments and pass-through runners removed."""
        return self._unwrapped(words)

    def _references_from(
        self, command: str, directory: str | Callable[[str], str]
    ) -> Iterator[FileReference]:
        """`references`, as checkout-relative paths for a command run in `directory`."""
        if not isinstance(directory, str):
            directory = directory(command)
        for reference in self.references(command):
            path = posixpath.normpath(posixpath.join(directory, reference.path))
            yield FileReference(path, reference.use)

    def _pytest_messages(self, items: Sequence[ReferencingItemInterface]) -> tuple[str, ...]:
        """A plan whose pytest commands name a TypeScript or JavaScript file: pytest runs
        Python, so the plan is accepted, built, and then fails verification however good
        the work is (measured: `pytest -q tests/__tests__/x.test.ts` on a Next.js repository)."""
        messages: list[str] = []
        for item in items:
            wrong = sorted(
                {
                    path
                    for command in item.verification.commands
                    for path in self._non_python_pytest_targets(command)
                }
            )
            if wrong:
                messages.append(
                    f"item {item.item_id!r} runs pytest on {', '.join(wrong)}, which "
                    "is not a Python file: pytest cannot run it. Verify with this "
                    "repository's own test runner (an npm script, for example) instead"
                )
        return tuple(messages)

    def _non_python_pytest_targets(self, command: str) -> Iterator[str]:
        from vibey.domain.engine.services.plan_references import PlanReferences

        for words, _, _ in self._segments(command):
            words = self._unwrapped(words)
            if not words:
                continue
            name, arguments = posixpath.basename(words[0]), words[1:]
            if self._interpreter(name) is not None and arguments[:2] == ["-m", "pytest"]:
                arguments = arguments[2:]
            elif name not in {"pytest", "py.test"}:
                continue
            for reference in self._pytest_targets(arguments):
                if posixpath.splitext(reference.path)[1] in PlanReferences._NON_PYTHON_SUFFIXES:
                    yield reference.path

    @staticmethod
    def _missing_messages(grouped: Mapping[str, list[UnresolvedReference]]) -> tuple[str, ...]:
        return tuple(
            f"item {item_id!r} verification needs files nothing provides: "
            + "; ".join(
                f"{reference.path} (the command {reference.command!r} {reference.use} it)"
                for reference in references
            )
            + ". Each is neither in the checkout nor listed in files_touched_hint by this "
            "item or an item it depends on: verify only with files that exist, or have "
            "this item (or one it depends on) create the file and list it in "
            "files_touched_hint"
            for item_id, references in grouped.items()
        )

    def _declared(
        self, item: ReferencingItemInterface, by_id: Mapping[str, ReferencingItemInterface]
    ) -> frozenset[str]:
        """The paths the item and every item it transitively depends on declare."""
        declared: set[str] = set()
        seen: set[str] = set()
        pending = [item.item_id]
        while pending:
            current = by_id.get(pending.pop())
            if current is None or current.item_id in seen:
                continue
            seen.add(current.item_id)
            declared.update(
                path for hint in current.files_touched_hint if (path := self._path(hint))
            )
            pending.extend(current.depends_on)
        return frozenset(declared)

    @staticmethod
    def _declares(declared: frozenset[str], path: str) -> bool:
        """Whether a declared path is this file or a directory holding it."""
        return any(path == entry or path.startswith(f"{entry}/") for entry in declared)

    def _segments(self, command: str) -> Iterator[tuple[list[str], list[str], list[str]]]:
        """Each simple command: its words, the files it redirects in, the files it
        redirects out. Nothing when the command cannot be split."""
        from vibey.domain.engine.services.plan_references import PlanReferences

        lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        try:
            parts = list(lexer)
        except ValueError:
            return
        words: list[str] = []
        reads: list[str] = []
        writes: list[str] = []
        index = 0
        while index < len(parts):
            part = parts[index]
            if part in PlanReferences._OUTPUT_REDIRECTS or part == "<":
                target = parts[index + 1] if index + 1 < len(parts) else ""
                if path := self._path(target):
                    (reads if part == "<" else writes).append(path)
                index += 2
                continue
            if part.startswith(("<", ">")):
                # `>&` duplicates a descriptor and `<<` opens a here-document: the word
                # after either is not a file in the checkout.
                index += 2
                continue
            if set(part) <= PlanReferences._SEPARATOR_CHARACTERS:
                yield words, reads, writes
                words, reads, writes = [], [], []
            else:
                words.append(part)
            index += 1
        yield words, reads, writes

    def _operands(self, words: list[str]) -> Iterator[FileReference]:
        """The files one simple command executes or reads by its own arguments."""
        from vibey.domain.engine.services.plan_references import PlanReferences

        words = self._unwrapped(words)
        if not words:
            return
        program, arguments = words[0], words[1:]
        name = posixpath.basename(program)
        interpreter = self._interpreter(name)
        if interpreter is not None:
            yield from self._interpreted(interpreter, arguments)
        elif name in {"pytest", "py.test"}:
            yield from self._pytest_targets(arguments)
        elif name in PlanReferences._READERS:
            for argument in arguments:
                if path := self._path(argument):
                    yield FileReference(path, ReferenceUse.READS)
        elif "/" in program and (path := self._path(program)):
            yield FileReference(path, ReferenceUse.EXECUTES)

    def _interpreted(self, inline: str, arguments: list[str]) -> Iterator[FileReference]:
        from vibey.domain.engine.services.plan_references import PlanReferences

        index = 0
        while index < len(arguments):
            argument = arguments[index]
            if argument == inline:
                return
            if argument == "-m":
                if arguments[index + 1 : index + 2] == ["pytest"]:
                    yield from self._pytest_targets(arguments[index + 2 :])
                return
            if argument.startswith("-"):
                index += 2 if argument in PlanReferences._VALUED_OPTIONS else 1
                continue
            if path := self._path(argument):
                yield FileReference(path, ReferenceUse.EXECUTES)
            return

    def _pytest_targets(self, arguments: list[str]) -> Iterator[FileReference]:
        from vibey.domain.engine.services.plan_references import PlanReferences

        index = 0
        while index < len(arguments):
            argument = arguments[index]
            index += 1
            if argument in PlanReferences._PYTEST_VALUED:
                index += 1
                continue
            target = argument.partition("::")[0]
            if (target.endswith(".py") or "/" in target) and (path := self._path(target)):
                yield FileReference(path, ReferenceUse.READS)

    @staticmethod
    def _interpreter(name: str) -> str | None:
        """The inline-code option of the interpreter `name` is, or None if it is none.
        A versioned name (`python3.12`) is its interpreter."""
        from vibey.domain.engine.services.plan_references import PlanReferences

        if name in PlanReferences._INTERPRETERS:
            return PlanReferences._INTERPRETERS[name]
        stem = name.rstrip("0123456789.")
        return PlanReferences._INTERPRETERS.get(stem) if stem != name else None

    @staticmethod
    def _unwrapped(words: list[str]) -> list[str]:
        """The command itself: leading assignments and pass-through wrappers removed."""
        from vibey.domain.engine.services.plan_references import PlanReferences

        index = 0
        while index < len(words):
            word = words[index]
            if (
                "=" in word
                and not word.startswith(("-", "/", "."))
                or word in PlanReferences._WRAPPERS
            ):
                index += 1
            elif word in PlanReferences._RUNNERS and words[index + 1 : index + 2] == ["run"]:
                index += 2
                while index < len(words) and words[index].startswith("-"):
                    index += 1
            else:
                break
        return words[index:]

    @staticmethod
    def _path(raw: str) -> str | None:
        """A checkout-relative path, or None when the word cannot be resolved to one."""
        from vibey.domain.engine.services.plan_references import PlanReferences

        if (
            not raw
            or raw.startswith(("/", "-"))
            or not PlanReferences._UNRESOLVABLE.isdisjoint(raw)
        ):
            return None
        path = posixpath.normpath(raw)
        if path in {".", ".."} or path.startswith("../"):
            return None
        return path
