# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for the container runtime vibey drives for its SearXNG (ADR-0102).

Implemented by `infrastructure/searxng/container_runtime.py`. Every method but `find` and `vet`
runs fixed commands and blocks; a runtime that `vet` refuses, or an image other than the pinned
one, raises ValueError (its message cleaned) before anything runs.
Interfaces declare; they never consume.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.runtime_outcome import RuntimeOutcome
    from vibey.infrastructure.engine.models.runtime_refusal import RuntimeRefusal


@runtime_checkable
class ContainerRuntimeInterface(Protocol):
    """Each command may be pinned (`host`) to the local docker endpoint a caller checked
    (`endpoint`), so it goes there whatever context is current by then; "" for none."""

    def find(self) -> str | None:
        """podman, else docker, found once in vibey's trusted folders (never the PATH), and only
        one that passes `vet`'s checks on its file; None when neither. With both found, a podman
        that does not answer (`podman info` fails: its machine is stopped) gives way to a docker
        that does; when neither answers, podman."""
        ...

    def endpoint(self, runtime: str) -> str | None:
        """The endpoint of docker's current CLI context (`unix://...`, `ssh://...`), cleaned of
        terminal control and read without contacting any daemon; "" for podman; None when it
        cannot be read."""
        ...

    @staticmethod
    def is_local(where: str | None) -> bool:
        """Whether `endpoint`'s answer is this computer's own daemon: "" (podman), a `unix://`
        socket or an `npipe://` pipe; never None (unreadable) or `ssh://`/`tcp://`."""
        ...

    def vet(self, runtime: str) -> RuntimeRefusal | None:
        """Why `runtime` may not be run (None when it may), as a typed `RuntimeProblem`: not
        podman or docker in a trusted folder, a link leading outside them, not there, not a
        regular executable, writable by its group or anyone, or someone else's. It need not be
        the one `find` would choose now."""
        ...

    def image_present(self, runtime: str, image: str, *, host: str = ...) -> bool:
        """Whether the image is already here. Downloads nothing."""
        ...

    def pull(self, runtime: str, image: str, *, host: str = ...) -> RuntimeOutcome:
        """Download the image, bounded by the install bound."""
        ...

    def remove_container(self, runtime: str, uid: int, *, host: str = ...) -> RuntimeOutcome:
        """Remove `uid`'s container, running or not, only when its labels say vibey started it
        for `uid`; an absent one is removed already, and one without that label is left and
        said."""
        ...

    def remove_image(self, runtime: str, image: str, *, host: str = ...) -> RuntimeOutcome:
        """Remove the image; an absent one is removed already."""
        ...
