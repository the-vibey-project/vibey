# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from pathlib import Path

from vibey.application.engine.services.interfaces.hub_locator_interface import HubLocatorInterface
from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.session_web_state import SessionWebState
from vibey.domain.engine.services.no_web_reasons import NoWebReasons
from vibey.infrastructure.engine.services.interfaces.loop_run_web_interface import (
    LoopRunWebInterface,
)


class LoopRunWeb(LoopRunWebInterface):
    """A run's web access on the service side (ADR-0139). The request names the run's token
    file, which must lie in this computer's run snapshots; the hub's address is the one this
    service finds, never one a message gives. The token itself is never read here."""

    def __init__(self, *, hub: HubLocatorInterface | None, snapshots: Path | None) -> None:
        self._hub = hub
        self._snapshots = snapshots

    def reason_to_reject(self, request: RunRequest) -> str | None:
        reasons = NoWebReasons.REASON_NAMES.values()
        if request.web_reason is not None and request.web_reason not in reasons:
            return "web_reason is not one of the fixed reasons"
        if request.web_token_file is None:
            return None
        if self._snapshots is None or not Path(request.web_token_file).resolve().is_relative_to(
            self._snapshots.resolve()
        ):
            return "web_token_file is outside this loop's run snapshots"
        return None

    def environment(self, request: RunRequest) -> dict[str, str]:
        reasons = NoWebReasons.no_web_reasons()
        if request.web_token_file is None:
            reason = request.web_reason or SessionWebState.NOT_GIVEN
            return {SessionWebState.STATE_VARIABLE: reasons.state(reason)}
        url = None if self._hub is None else self._hub.url()
        if url is None:
            return {SessionWebState.STATE_VARIABLE: reasons.state(SessionWebState.NO_HUB)}
        return {
            SessionWebState.HUB_URL_VARIABLE: url,
            SessionWebState.TOKEN_FILE_VARIABLE: request.web_token_file,
        }
