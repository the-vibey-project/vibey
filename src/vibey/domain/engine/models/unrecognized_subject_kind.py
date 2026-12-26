# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from dataclasses import dataclass
from typing import ClassVar

from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.domain.engine.models.unrecognized_value import UnrecognizedValue

type StoredSubjectKind = SubjectKind | UnrecognizedSubjectKind


@dataclass(frozen=True, slots=True)
class UnrecognizedSubjectKind(UnrecognizedValue):
    """A stored subject kind this vibey has no `SubjectKind` member for (vibey#642)."""

    members: ClassVar[frozenset[str]] = frozenset(m.value for m in SubjectKind)
