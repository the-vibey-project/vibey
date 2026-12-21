# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.input_store_error import InputStoreError


class InputStoreUnavailable(InputStoreError):
    """The person's run input store did not answer: a network store (`[inputs] store =
    "seaweedfs"`) that could not be reached, timed out, or answered with a server error
    (ADR-0105). Retryable: nothing about the inputs is wrong, and nothing was added."""
