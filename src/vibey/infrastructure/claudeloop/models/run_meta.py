# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class RunMeta:
    run_id: str
    pid: int
    cwd: str
    started_at: str
    session_id: str | None = None
    plan_path: str | None = None
    status: str = "active"  # active | stopped | finished | failed
    phase: str | None = None
    attempt: int = 0
    waiting_until: str | None = None
    model: str | None = None
    effort: str | None = None
    preset: str | None = None
    capacity: str | None = None
    # Which backend this run talks to (domain.backend.BackendIdentity as text) and
    # the profile that selected it. Read back by `resume` so a session is never
    # continued against a backend that did not produce its transcript.
    backend: str | None = None
    profile: str | None = None
    # The names of the MCP servers the run's capability snapshot gives it (SP-LOOPS
    # Phase 4, R12), and nothing else of them: no command, URL or environment name.
    # Read back by `connector add`, which refuses a name the snapshot already gives
    # before anything is queued, so the run's next connect never meets the clash.
    snapshot_mcp_servers: list[str] = field(default_factory=list)

    # Whether this run was told to use only the MCP servers it was handed (`--strict-mcp`).
    # Read back by `resume`, so a session never gains the person's connectors later.
    strict_mcp: bool = False

    # Whether file tools are held inside the run's own folders (`--confine-writes`).
    confine_writes: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RunMeta:
        return cls(
            run_id=str(data["run_id"]),
            pid=int(data["pid"]),
            cwd=str(data["cwd"]),
            started_at=str(data["started_at"]),
            session_id=data.get("session_id"),
            plan_path=data.get("plan_path"),
            status=str(data.get("status", "active")),
            phase=data.get("phase"),
            attempt=int(data.get("attempt", 0)),
            waiting_until=data.get("waiting_until"),
            model=data.get("model"),
            effort=data.get("effort"),
            preset=data.get("preset"),
            capacity=data.get("capacity"),
            backend=data.get("backend"),
            profile=data.get("profile"),
            snapshot_mcp_servers=[str(name) for name in data.get("snapshot_mcp_servers") or ()],
            strict_mcp=bool(data.get("strict_mcp", False)),
            confine_writes=bool(data.get("confine_writes", False)),
        )
