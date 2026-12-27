# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass


@dataclass(frozen=True)
class Model:
    """The model side of the fit — read, never assumed."""

    name: str
    size_gb: float
    context_length: int
    # Whether the runner had this model LOADED when it was read. Resident, `size_gb` is the
    # runner's own reading of what the model occupies and `context_length` is the window in
    # use (`/api/ps`). Not resident, `size_gb` is its weights on disk (`/api/tags`) and
    # `context_length` the maximum its metadata states (`/api/show`) -- a lower bound on
    # what loading it will occupy, because the context's KV cache and the compute buffers
    # come on top. The two must not pass for each other, so `decide()` says which it had.
    resident: bool = True
