# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass, field

from vibey.domain.engine.models.plugin_system import PluginSystem
from vibey.domain.engine.services.engine import Engine
from vibey.domain.engine.services.interfaces.engine_affordances_interface import (
    EngineAffordancesInterface,
)


@dataclass(frozen=True, slots=True)
class EngineAffordances(EngineAffordancesInterface):
    """What a person can hand a loop besides its plan -- the menus an editor may offer.

    `None` is unknown: nothing in the tree shows it either way, and no menu is offered for
    it. A value is set on a descriptor only where the runner's own code or `--help` shows it,
    and `evidence` names where, by the field it proves. Never from memory or a vendor's
    marketing. An unknown field may carry evidence too, starting `unknown: `, saying why it
    is unknown -- a withdrawn claim keeps its reason.
    """

    images: bool | None = None
    files: bool | None = None
    paste_text: bool | None = None
    paste_images: bool | None = None
    plugins: PluginSystem | None = None
    mcp: bool | None = None
    skills: bool | None = None
    web_search: bool | None = None
    evidence: Mapping[str, str] = field(default_factory=dict)

    def full_access_gaps(self) -> tuple[str, ...]:
        """What a lane on this engine is not shown to have: every skill, plugins (Claude's own
        plugins or vibey's bundle), every MCP server, and web search with the research tools
        beside it (#1666).

        Every lane is meant to have all four. Unknown is a gap, not a grant -- a capability
        nothing in the tree shows is not one to assume -- so the answer is only ever shorter
        because a runner's code was read, never because a field was left blank.
        """
        gaps: list[str] = []
        if self.skills is not True:
            gaps.append("skills")
        if self.plugins not in Engine._PLUGIN_GRANTS:
            gaps.append("plugins")
        if self.mcp is not True:
            gaps.append("mcp")
        if self.web_search is not True:
            gaps.append("web_search")
        return tuple(gaps)
