# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SearxngProvisioner` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.searxng_offer import SearxngOffer
    from vibey.application.engine.contracts.searxng_prepared import SearxngPrepared
    from vibey.domain.engine.models.searxng_provision import SearxngProvision


@runtime_checkable
class SearxngProvisionerInterface(Protocol):
    def offer(self) -> SearxngOffer: ...

    def installed(self) -> SearxngProvision | None:
        """The record as installed, possibly by an earlier pin (to recognise its SearXNG and to update it, never to run it); None when there is none vibey can believe."""
        ...

    def provisioned(self) -> bool: ...

    def record(self) -> SearxngProvision | None:
        """The person's record, or None when there is none vibey can believe."""
        ...

    def refusal(self) -> str: ...

    def runtime_gone(self) -> bool: ...

    def disabled(self) -> bool: ...

    def disable(self) -> None: ...

    def busy(self) -> str: ...

    def prepare(self) -> SearxngPrepared: ...

    def answering(self) -> bool: ...

    def image_present(self) -> bool:
        """Whether the image vibey's record names is here (asks the runtime; downloads nothing)."""
        ...

    def remove_container(self) -> str: ...

    def purge(self) -> list[str]:
        """Remove the image vibey's record names and both files; what could not be removed."""
        ...
