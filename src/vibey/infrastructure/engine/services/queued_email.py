# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An email, sent through its surface lane (draft ADR-0047 §7).

The lane's errors propagate unchanged; there is no fallback to the backend.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.infrastructure.engine.services.interfaces.queued_email_interface import (
    QueuedEmailInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.interfaces.surface_lane_client_interface import (
        SurfaceLaneClientInterface,
    )


class QueuedEmail(QueuedEmailInterface):
    """A send that returns means the broker holds it, not that it was delivered.

    A later failure is a dead letter; `vibey surface dead-letters` (#1011, not yet built) lists it.
    """

    def __init__(self, client: SurfaceLaneClientInterface) -> None:
        self._client = client

    async def send_email(
        self, to_addr: str, subject: str, body: str, *, idempotency_key: str | None = None
    ) -> None:
        await self._client.call(
            SurfaceName.EMAIL,
            "send_email",
            {"to_addr": to_addr, "subject": subject, "body": body},
            idempotency_key=idempotency_key,
        )
