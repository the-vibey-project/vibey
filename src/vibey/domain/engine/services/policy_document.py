# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.services.interfaces.policy_document_interface import (
    PolicyDocumentInterface,
)


@dataclass(frozen=True, slots=True)
class PolicyDocument(PolicyDocumentInterface):
    """One broker policy, as the management API takes and reports it."""

    name: str
    pattern: str
    apply_to: str
    definition: dict[str, object]
    priority: int = 0

    def body(self) -> dict[str, object]:
        """The management API's policy document."""
        return {
            "pattern": self.pattern,
            "definition": dict(self.definition),
            "priority": self.priority,
            "apply-to": self.apply_to,
        }

    def matches(self, observed: object) -> bool:
        """Whether a policy read back from the broker is this one (12.e)."""
        if not isinstance(observed, dict):
            return False
        return (
            observed.get("pattern") == self.pattern
            and observed.get("definition") == self.definition
            and observed.get("priority") == self.priority
            and observed.get("apply-to") == self.apply_to
        )
