# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.remote_state import RemoteState
from vibey.domain.engine.services.interfaces.remote_status_interface import RemoteStatusInterface


@dataclass(frozen=True)
class RemoteStatus(RemoteStatusInterface):
    """What one dispatched command has come to. `exit_code` and the output are set once the
    state is `DONE`; `url` once the forge shows the run."""

    request_id: str
    state: RemoteState
    url: str = ""
    exit_code: int | None = None
    stdout: str = ""
    stderr: str = ""
    detail: str = ""

    @property
    def finished(self) -> bool:
        return self.state in (RemoteState.DONE, RemoteState.FAILED)

    def as_dict(self) -> dict[str, object]:
        return {
            "request_id": self.request_id,
            "state": self.state.value,
            "url": self.url,
            "exit_code": self.exit_code,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "detail": self.detail,
        }
