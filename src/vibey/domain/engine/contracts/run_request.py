# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.run_purpose import RunPurpose
from vibey.domain.engine.models.run_supersede import RunSupersede


@dataclass(frozen=True, slots=True)
class RunRequest:
    run_id: UUID
    loop_id: Loop
    engine_id: str
    route_id: UUID | None
    model_pin: str | None
    purpose: RunPurpose
    args: tuple[str, ...]
    cwd: str
    run_dir: str | None
    supersedes: RunSupersede | None
    deadline_seconds: int
    start_by: datetime
    capture_output: bool
    requested_at: datetime
    caller: str
    #: ADR-0139: a profile the service declares, and the digest of what the caller expects of
    #: it. Both or neither.
    profile: str | None = None
    profile_digest: str | None = None
    #: The run's web access (ADR-0139): where its own token file is, or why it has none. A
    #: path and a fixed reason name; never a token, an address or a variable.
    web_token_file: str | None = None
    web_reason: str | None = None

    def __post_init__(self) -> None:
        from vibey.domain.engine.services.run_protocol import RunProtocol

        if not self.cwd.startswith("/"):
            raise ValueError(f"RunRequest.cwd must be absolute, got {self.cwd!r}")
        if self.deadline_seconds < 1:
            raise ValueError(
                f"RunRequest.deadline_seconds must be at least 1, got {self.deadline_seconds}"
            )
        if (self.profile is None) != (self.profile_digest is None):
            raise ValueError("RunRequest.profile and profile_digest go together")
        if self.web_token_file is not None:
            if self.web_reason is not None:
                raise ValueError("RunRequest has a web token file or a reason, not both")
            if not self.web_token_file.startswith("/"):
                raise ValueError("RunRequest.web_token_file must be absolute")
        RunProtocol._require_aware(
            "RunRequest", start_by=self.start_by, requested_at=self.requested_at
        )
