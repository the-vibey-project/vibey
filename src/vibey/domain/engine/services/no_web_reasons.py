# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Why a session has no web, carried in the one name it is given (SP-LOOPS Phase 6, Task 6).

A session with no web is given exactly `VIBEY_WEB_STATE`, and no other web name. Its value is
`none:<reason name>`, where the name is one of the fixed few below, each standing for one of the
fixed reasons in `session_web_state.py`: no new environment name is needed for the reason to
reach the session's own `vibey search`, which says it in the same words the plan does.

Only a fixed name is ever written: a reason the worker does not know by name is written as bare
`none`, so free text never reaches an environment. Reading is the other way round: bare `none`,
or a name this vibey does not know, says only `UNSAID`, and anything that is not `none` at all
is not a no-web state. Pure. Declared by
`interfaces/no_web_reasons_interface.py::NoWebReasonsInterface`.
"""

from __future__ import annotations

import functools
from collections.abc import Mapping
from typing import Final

from vibey.capabilities.runners.models.web_grant_names import WebGrantNames
from vibey.domain.engine.models.session_web_state import SessionWebState
from vibey.domain.engine.services.interfaces.no_web_reasons_interface import NoWebReasonsInterface


class NoWebReasons(NoWebReasonsInterface):
    """Declared by `interfaces/no_web_reasons_interface.py::NoWebReasonsInterface`."""

    REASON_NAMES: Final[Mapping[str, str]] = {
        "no-hub": SessionWebState.NO_HUB,
        "no-run-folder": SessionWebState.NO_RUN_FOLDER,
        "no-token": SessionWebState.NO_TOKEN,
        "not-given": SessionWebState.NOT_GIVEN,
    }

    """Each fixed reason's name, as it travels in `VIBEY_WEB_STATE`."""

    def __init__(self, names: Mapping[str, str] = REASON_NAMES) -> None:
        self._texts = dict(names)
        self._names = {text: name for name, text in names.items()}

    def state(self, reason: str) -> str:
        name = self._names.get(reason)
        return (
            WebGrantNames.NO_WEB
            if name is None
            else f"{WebGrantNames.NO_WEB}{WebGrantNames.REASON_SEPARATOR}{name}"
        )

    def reason(self, state: str) -> str | None:
        head, _, name = state.strip().partition(WebGrantNames.REASON_SEPARATOR)
        if head != WebGrantNames.NO_WEB:
            return None
        return self._texts.get(name, SessionWebState.UNSAID)

    @classmethod
    @functools.cache
    def no_web_reasons(cls) -> NoWebReasons:
        return NoWebReasons()
