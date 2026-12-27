# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from vibey.domain.engine.services.interfaces.web_tool_trust_interface import WebToolTrustInterface

if TYPE_CHECKING:
    from vibey.domain.engine.models.web_tool_settings import WebToolSettings


class WebToolTrust(WebToolTrustInterface):
    """The person grants; a project only narrows. Declared by
    `interfaces/web_tools_interface.py::WebToolTrustInterface`."""

    def merge(
        self, user: WebToolSettings, project: WebToolSettings, project_keys: frozenset[str]
    ) -> WebToolSettings:
        from vibey.domain.engine.services.web_tools import WebTools

        changes: dict[str, object] = {}
        for key in WebTools.LOWER_ONLY:
            if key in project_keys:
                changes[key] = min(getattr(user, key), getattr(project, key))
        if "deny_hosts" in project_keys:
            changes["deny_hosts"] = (*user.deny_hosts, *project.deny_hosts)
        if "allow_hosts" in project_keys:
            changes["allow_hosts"] = self._both(user.allow_hosts, project.allow_hosts)
        if "content_types" in project_keys:
            kept = set(project.content_types)
            changes["content_types"] = tuple(k for k in user.content_types if k in kept)
        return replace(user, **changes)  # type: ignore[arg-type]

    @staticmethod
    def _both(
        user: tuple[str, ...] | None, project: tuple[str, ...] | None
    ) -> tuple[str, ...] | None:
        """The hosts both lists allow: for two entries, the narrower when one covers the other.
        Nothing in common is the empty list -- nothing allowed, never anything."""
        from vibey.domain.engine.services.web_tools import WebTools

        if project is None:
            return user
        if user is None:
            return project
        both: list[str] = []
        for mine in user:
            for theirs in project:
                if WebTools._covers(mine, theirs):
                    both.append(theirs)
                elif WebTools._covers(theirs, mine):
                    both.append(mine)
        return tuple(dict.fromkeys(both))
