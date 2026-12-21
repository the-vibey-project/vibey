# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class SlotWaitInterface(Protocol):
    """Waits, bounded, for a local model to come free before a request is sent to it."""

    @property
    def seconds(self) -> int:
        """The longest it waits; 0 never waits, and a request is sent at once."""
        ...

    def wait(self, base_url: str, model: str, num_ctx: int) -> float:
        """Seconds it took the model at `base_url` to answer a one-token request for `model`
        at `num_ctx` -- the window the request will ask for, so the model is loaded as it
        will be used. A runner that does not answer at all is a transport failure
        (`urllib.error.URLError`); one that answers but did not come free within `seconds`
        is `ReviewRefused` coded `model_busy`; one that refuses is coded `model_refused`."""
        ...
