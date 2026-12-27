# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.infrastructure.engine.services.interfaces.forbidden_environment_interface import (
    ForbiddenEnvironmentInterface,
)


@dataclass(frozen=True, slots=True)
class ForbiddenEnvironment(ForbiddenEnvironmentInterface):
    """Names no allow-list may admit, whatever it declares.

    `prefixes` forbid every name that starts with one; `markers` forbid every name that
    contains one. `overlay_grants` names, exactly, the forbidden names vibey itself may still lay
    over a child's environment (`ChildEnvironment`'s overlay) -- never admitted by any allow-list,
    so a worker's own copy is never inherited. `web_settings` are the forbidden names, or the
    start of them, that vibey reads as its own web search settings: refusing an entry that carries
    one also says what a project does instead. Declared by
    `interfaces/child_environment_interface.py`.
    """

    prefixes: tuple[str, ...] = ()
    markers: tuple[str, ...] = ()
    overlay_grants: tuple[str, ...] = ()
    web_settings: tuple[str, ...] = ()

    def forbids(self, name: str) -> bool:
        return name.startswith(self.prefixes) or any(marker in name for marker in self.markers)

    def grants_overlay(self, name: str) -> bool:
        """Whether vibey's own overlay may set `name` although no allow-list may admit it."""
        return name in self.overlay_grants

    def forbids_prefix(self, prefix: str) -> bool:
        """Whether a declared prefix could admit a forbidden name: it lies under a
        forbidden prefix, it covers one (`VIB*`, `*`), or it carries a marker."""
        return (
            prefix.startswith(self.prefixes)
            or any(forbidden.startswith(prefix) for forbidden in self.prefixes)
            or any(marker in prefix for marker in self.markers)
        )

    def refusal(self, entry: str) -> str:
        """Why a declared `entry` (`NAME`, or `PREFIX*`) is refused, naming it: for one of
        vibey's own web search settings, also what the project does instead."""
        reason = f"{entry} can never be passed to a child process"
        if any(setting in entry for setting in self.web_settings):
            reason += (
                "; vibey reads it as its own web search setting, so give the project's own key"
                " or address another name in its own environment and declare that"
            )
        return reason
