# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of one hold of the machine's test lock. Interfaces declare; they never consume."""

from typing import Protocol, runtime_checkable


@runtime_checkable
class MachineLockHoldInterface(Protocol):
    """A taken lock: its descriptor, to hand to children, and its release."""

    @property
    def fd(self) -> int:
        """The locked descriptor, to pass to the run's child."""
        ...

    def release(self) -> None:
        """Unlock and close, once. Only after every inheritor has exited."""
        ...
