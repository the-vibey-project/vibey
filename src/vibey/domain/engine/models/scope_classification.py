# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ScopeClassification:
    """Why a question is, or is not, scope-widening -- the evidence, not a verdict."""

    yes_no: bool
    extends: bool
    #: Every artefact the question names, canonical names in declaration order.
    artefacts: tuple[str, ...]
    #: The subset of `artefacts` the intake does not name.
    beyond_intake: tuple[str, ...]
    #: Whether the question asks about delivering what the intake asks for -- committing
    #: or applying the change, or using something the intake itself provides. Such a
    #: question is never widening: declining it is no deliverable, not a narrower one.
    delivers: bool = False

    @property
    def widening(self) -> bool:
        return self.yes_no and self.extends and bool(self.beyond_intake) and not self.delivers
