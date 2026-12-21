# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from datetime import datetime
from typing import Protocol, runtime_checkable


@runtime_checkable
class TurnSignalsInterface(Protocol):
    rate_limit_status: str | None

    rate_limit_type: str | None

    resets_at: datetime | None

    utilization: float | None

    overage_status: str | None

    overage_resets_at: datetime | None

    overage_disabled_reason: str | None

    api_error_status: int | None

    assistant_error: str | None

    error_code: str | None

    disabled_reason: str | None

    can_purchase: bool | None

    result_text: str | None

    local_backend: bool
