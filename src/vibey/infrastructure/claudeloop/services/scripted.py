# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import os
from collections.abc import Callable
from dataclasses import fields
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from structlog.stdlib import BoundLogger

from vibey.domain.claudeloop.models.structured_verdict import StructuredVerdict
from vibey.domain.claudeloop.services.turn_signals import TurnSignals
from vibey.infrastructure.claudeloop.models.agent_script import AgentScript
from vibey.infrastructure.claudeloop.models.scripted_turn import ScriptedTurn
from vibey.infrastructure.claudeloop.services.interfaces.scripted_interface import ScriptedInterface
from vibey.infrastructure.claudeloop.services.logging import Logging
from vibey.infrastructure.claudeloop.services.scripted_capacity_probe import ScriptedCapacityProbe

if TYPE_CHECKING:
    from vibey.infrastructure.claudeloop.services.scripted_agent_gateway import ScriptedAgentGateway


class Scripted(ScriptedInterface):
    """JSON-scripted AgentGateway / CapacityProbe for system-live tests.

    Activated only via the composition-root test gate in ``bootstrap`` when both
    ``CLAUDELOOP_ALLOW_TEST_AGENT=1`` and ``CLAUDELOOP_TEST_AGENT_SCRIPT`` are set.
    Not a user-facing feature.
    """

    ALLOW_TEST_AGENT_ENV = "CLAUDELOOP_ALLOW_TEST_AGENT"

    TEST_AGENT_SCRIPT_ENV = "CLAUDELOOP_TEST_AGENT_SCRIPT"

    OnEvent = Callable[[dict[str, object]], None]

    @staticmethod
    def _logger() -> BoundLogger:
        return Logging.get_logger(component="agent.scripted")

    @staticmethod
    def load_agent_script(path: Path | str) -> AgentScript:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("agent script root must be a JSON object")
        probes_raw = raw.get("probes", [{"signals": {}}])
        turns_raw = raw.get("turns", [])
        if not isinstance(probes_raw, list) or not isinstance(turns_raw, list):
            raise ValueError("agent script 'probes' and 'turns' must be arrays")
        if not turns_raw:
            raise ValueError("agent script must include at least one turn")
        probes = tuple(Scripted._parse_signals(item) for item in probes_raw)
        turns = tuple(Scripted._parse_turn(item) for item in turns_raw)
        return AgentScript(probes=probes, turns=turns)

    @staticmethod
    def resolve_test_agent_from_env(
        *,
        on_event: Scripted.OnEvent | None = None,
    ) -> tuple[ScriptedAgentGateway, ScriptedCapacityProbe] | None:
        """Return scripted adapters when the test gate is fully enabled.

        Raises ``RuntimeError`` if the script path is set without the allow flag.
        """
        from vibey.infrastructure.claudeloop.services.scripted_agent_gateway import (
            ScriptedAgentGateway,
        )

        allow = os.environ.get(Scripted.ALLOW_TEST_AGENT_ENV, "").strip()
        script_path = os.environ.get(Scripted.TEST_AGENT_SCRIPT_ENV, "").strip()
        if script_path and allow not in {"1", "true", "TRUE", "yes", "YES"}:
            raise RuntimeError(
                f"{Scripted.TEST_AGENT_SCRIPT_ENV} is set but {Scripted.ALLOW_TEST_AGENT_ENV}=1 is "
                "required. The scripted agent is test-only and will not activate "
                "without the allow flag."
            )
        if not script_path:
            return None
        Scripted._logger().warning(
            "test_agent.loading",
            script=script_path,
            detail="test-only scripted agent — not for production",
        )
        script = Scripted.load_agent_script(script_path)
        gateway = ScriptedAgentGateway(list(script.turns), on_event=on_event)
        probe = ScriptedCapacityProbe(list(script.probes))
        return gateway, probe

    @staticmethod
    def _parse_turn(item: object) -> ScriptedTurn:
        if not isinstance(item, dict):
            raise ValueError("each turn must be a JSON object")
        signals = Scripted._parse_signals(item.get("signals", {}))
        verdict_raw = item.get("verdict")
        verdict = Scripted._parse_verdict(verdict_raw) if verdict_raw is not None else None
        raw_events_raw = item.get("raw_events", [])
        if not isinstance(raw_events_raw, list):
            raise ValueError("raw_events must be an array")
        raw_events = tuple(
            {str(k): v for k, v in event.items()}
            for event in raw_events_raw
            if isinstance(event, dict)
        )
        return ScriptedTurn(
            signals=signals,
            verdict=verdict,
            output_text=str(item.get("output_text", "")),
            session_id=str(item.get("session_id", "scripted-session")),
            cost_usd=float(item.get("cost_usd", 0.0)),
            raw_events=raw_events,
        )

    @staticmethod
    def _parse_signals(item: object) -> TurnSignals:
        if isinstance(item, dict) and "signals" in item and len(item) == 1:
            item = item["signals"]
        if not isinstance(item, dict):
            raise ValueError("signals must be a JSON object")
        data: dict[str, Any] = dict(item)
        for key in ("resets_at", "overage_resets_at"):
            if key in data and isinstance(data[key], str):
                data[key] = datetime.fromisoformat(data[key].replace("Z", "+00:00"))
        known = {f.name for f in fields(TurnSignals)}
        filtered = {k: v for k, v in data.items() if k in known}
        return TurnSignals(**filtered)

    @staticmethod
    def _parse_verdict(item: object) -> StructuredVerdict:
        if not isinstance(item, dict):
            raise ValueError("verdict must be a JSON object")
        remaining = item.get("remaining_work", ())
        remaining_t = tuple(str(x) for x in remaining) if isinstance(remaining, list) else ()
        blocked = item.get("blocked_on")
        return StructuredVerdict(
            complete=bool(item.get("complete", False)),
            remaining_work=remaining_t,
            blocked_on=None if blocked is None else str(blocked),
            summary=str(item.get("summary", "")),
        )
