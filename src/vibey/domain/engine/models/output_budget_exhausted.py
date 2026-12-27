# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

from vibey.domain.engine.models.failure_class import FailureClass

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.classified_failure import ClassifiedFailure


class OutputBudgetExhausted(ClassifiedFailure):
    """A local model spent its whole output budget without producing an answer.

    Observed on gpt-oss:20b: with `done_reason == "length"` the reply carries empty
    content and a full reasoning channel -- the reasoning consumed every token it was
    allowed. At temperature 0 an unchanged request fails the same way again, so this is
    raised only after one bounded retry with a larger budget and lighter reasoning.

    CAPACITY, not VIBEY or WORK: a configured resource limit refused the request, the way
    a vendor's quota does. It is NOT a `CapacityState`: `WindowExhausted` promises that
    waiting helps and `CreditsExhausted` that money does, and neither is true here --
    only a larger `VIBEY_OLLAMA_OUTPUT` / `VIBEY_OLLAMA_CONTEXT` (or a smaller prompt)
    changes the outcome. So it is a bounded Failure, never a Defer that would retry an
    identical request forever.
    """

    failure_class = FailureClass.CAPACITY

    def __init__(self, model: str, *, output_tokens: int, context_tokens: int) -> None:
        self.model = model
        self.output_tokens = output_tokens
        self.context_tokens = context_tokens
        super().__init__(
            f"{model} spent its whole output budget ({output_tokens} tokens in a "
            f"{context_tokens}-token context) without producing an answer, after a "
            "widened retry; raise VIBEY_OLLAMA_OUTPUT / VIBEY_OLLAMA_CONTEXT or shrink "
            "the prompt"
        )
