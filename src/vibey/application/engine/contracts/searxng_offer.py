# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SearxngOffer:
    """What is here, read-only, before vibey offers to install its SearXNG (ADR-0102).

    `runtime` is podman or docker by absolute path, or None; `own_url` names the variable when
    the person runs their own SearXNG (`VIBEY_SEARXNG_URL`); `answering` is true when a SearXNG
    already passes the identity check; `provisioned` when vibey installed one before; `short`
    and `port` are what the question says (the image's first twelve digest digits, the port)."""

    runtime: str | None
    own_url: str | None
    answering: bool
    provisioned: bool
    short: str
    port: int
    disabled: bool = False
    """The person stopped vibey's SearXNG for good (`vibey acp unload`, `vibey searxng
    uninstall`): nothing offers, loads or restarts it until `vibey searxng install`."""
    outdated: str = ""
    """`old -> new` digests when vibey installed it from an earlier pin: an update is offered
    (never applied on its own); "" when it runs the pinned image or nothing is installed."""
