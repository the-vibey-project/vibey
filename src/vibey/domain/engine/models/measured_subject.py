# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from dataclasses import dataclass
from typing import ClassVar

from vibey.domain.engine.models.unrecognized_subject_kind import StoredSubjectKind


@dataclass(frozen=True, slots=True)
class MeasuredSubject:
    """The one thing a measurement is about: a kind and its name.

    The name is published with the measurement, and publication rewrites anything
    that looks like an absolute path or an email address, so a subject is named
    `queue:job` or `gptoss:20b`, never `/v1/chat`.
    """

    MAX_NAME_CHARS: ClassVar[int] = 200

    kind: StoredSubjectKind
    name: str

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("a measured subject needs a name")
        if len(self.name) > self.MAX_NAME_CHARS:
            raise ValueError(f"a subject name is at most {self.MAX_NAME_CHARS} characters")
        if any(c < " " for c in self.name):
            raise ValueError("a subject name carries no control characters")
