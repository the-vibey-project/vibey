# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass, field

from vibey.domain.engine.services.session_principal import SessionPrincipal


@dataclass(frozen=True, slots=True)
class SessionRegistryEntry:
    """One session principal in the hub's registry, under the digest of its token (SP-LOOPS
    Phase 6, Task 7). The digest is what removing the entry needs; like a grant's, it is left out
    of the repr."""

    digest: str = field(repr=False)
    principal: SessionPrincipal
