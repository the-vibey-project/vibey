# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.vibey_error import VibeyError


class SovereignResearchUnavailable(VibeyError):
    """A research provider refused a topic rather than invent a source.

    A local model has no web access. Returning its recollection with a `source` field
    would put a fabricated citation into a design spec, which is worse than having no
    research step: a wrong answer that looks sourced survives review, and a missing one
    does not. Doctrine 10 requires the floor be declared to a human at the moment it is
    known, which is what this is (ADR-0027).

    It lives in the domain, not beside the provider that raises it, so the application's
    research handler can turn the refusal into a human gate without importing
    infrastructure. `evidence_name` is the file the provider looked for, or None when the
    topic reduces to no usable file name and no evidence file could ever match it.

    `evidence_supplied` says whether the operator supplied reading that could not be used
    (a file without a `source:` line, or with no body). That is a mistake to fix, not an
    absence to record: `[design.research] on_unavailable = "record_gap"` records a gap only
    when there was no evidence at all, and still parks this case for a person, so material
    the operator provided is never silently set aside.
    """

    def __init__(
        self,
        topic: str,
        detail: str,
        *,
        evidence_name: str | None = None,
        evidence_supplied: bool = False,
    ) -> None:
        self.topic = topic
        self.detail = detail
        self.evidence_name = evidence_name
        self.evidence_supplied = evidence_supplied
        super().__init__(detail)
