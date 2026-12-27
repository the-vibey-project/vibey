# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import TYPE_CHECKING, cast

from vibey.domain.codexloop.models.approval_policy import ApprovalPolicy
from vibey.domain.codexloop.models.configuration_error import ConfigurationError
from vibey.domain.codexloop.models.effort import Effort
from vibey.domain.codexloop.models.prompt import Prompt
from vibey.domain.codexloop.models.prompt_timing import PromptTiming
from vibey.domain.codexloop.models.resource_mutate import ResourceMutate
from vibey.domain.codexloop.models.sandbox_mode import SandboxMode
from vibey.domain.codexloop.models.set_approval import SetApproval
from vibey.domain.codexloop.models.set_cwd import SetCwd
from vibey.domain.codexloop.models.set_effort import SetEffort
from vibey.domain.codexloop.models.set_model import SetModel
from vibey.domain.codexloop.models.set_sandbox import SetSandbox
from vibey.domain.codexloop.models.snapshot import Snapshot
from vibey.domain.codexloop.models.stop import Stop
from vibey.domain.codexloop.models.wind_down_command import WindDownCommand
from vibey.domain.codexloop.services.interfaces.control_support_interface import (
    ControlSupportInterface,
)

if TYPE_CHECKING:
    from vibey.domain.codexloop.models.stop_outranks_result import StopOutranksResult


class ControlSupport(ControlSupportInterface):
    """Operator inbox commands: parse a JSON dict, never ignore unknown kinds."""

    ControlCommand = (
        Stop
        | Prompt
        | SetModel
        | SetEffort
        | SetApproval
        | SetSandbox
        | SetCwd
        | Snapshot
        | ResourceMutate
        | WindDownCommand
    )

    @staticmethod
    def parse_control(data: Mapping[str, object]) -> ControlSupport.ControlCommand:
        kind = data.get("kind")
        if not isinstance(kind, str):
            raise ConfigurationError("control command missing kind")
        builder = ControlSupport._BUILDERS.get(kind)
        if builder is None:
            raise ConfigurationError(f"unknown control command kind: {kind!r}")
        try:
            return builder(data)
        except (KeyError, TypeError, ValueError) as exc:
            raise ConfigurationError(f"invalid control command {kind!r}: {exc}") from exc

    @staticmethod
    def _parse_stop(_data: Mapping[str, object]) -> Stop:
        return Stop()

    @staticmethod
    def _parse_prompt(data: Mapping[str, object]) -> Prompt:
        return Prompt(text=str(data["text"]), timing=PromptTiming(str(data["timing"])))

    @staticmethod
    def _parse_set_model(data: Mapping[str, object]) -> SetModel:
        return SetModel(model=str(data["model"]))

    @staticmethod
    def _parse_set_effort(data: Mapping[str, object]) -> SetEffort:
        return SetEffort(effort=Effort(str(data["effort"])))

    @staticmethod
    def _parse_set_approval(data: Mapping[str, object]) -> SetApproval:
        return SetApproval(policy=ApprovalPolicy(str(data["policy"])))

    @staticmethod
    def _parse_set_sandbox(data: Mapping[str, object]) -> SetSandbox:
        return SetSandbox(sandbox=SandboxMode(str(data["sandbox"])))

    @staticmethod
    def _parse_set_cwd(data: Mapping[str, object]) -> SetCwd:
        return SetCwd(cwd=str(data["cwd"]))

    @staticmethod
    def _parse_snapshot(_data: Mapping[str, object]) -> Snapshot:
        return Snapshot()

    @staticmethod
    def _parse_resource_mutate(data: Mapping[str, object]) -> ResourceMutate:
        payload = data["payload"]
        if not isinstance(payload, Mapping):
            raise TypeError("resource_mutate payload must be a mapping")
        return ResourceMutate(payload=dict(cast(Mapping[str, object], payload)))

    @staticmethod
    def _parse_wind_down(data: Mapping[str, object]) -> WindDownCommand:
        return WindDownCommand(reason=str(data["reason"]))

    _BUILDERS: dict[str, Callable[[Mapping[str, object]], ControlCommand]] = {
        "stop": _parse_stop,
        "prompt": _parse_prompt,
        "set_model": _parse_set_model,
        "set_effort": _parse_set_effort,
        "set_approval": _parse_set_approval,
        "set_sandbox": _parse_set_sandbox,
        "set_cwd": _parse_set_cwd,
        "snapshot": _parse_snapshot,
        "resource_mutate": _parse_resource_mutate,
        "wind_down": _parse_wind_down,
    }

    @staticmethod
    def stop_outranks(commands: Sequence[ControlSupport.ControlCommand]) -> StopOutranksResult:
        """Stop always wins, but a pending wind-down is held, not dropped.

        When both Stop and WindDownCommand are present, Stop takes precedence
        and executes, but the WindDownCommand is preserved separately so it
        can be requeued or handled after the stop completes.
        """
        from vibey.domain.codexloop.models.stop_outranks_result import StopOutranksResult

        has_stop = any(isinstance(cmd, Stop) for cmd in commands)
        wind_down = next((cmd for cmd in commands if isinstance(cmd, WindDownCommand)), None)

        if has_stop and wind_down is not None:
            # Stop wins: filter out wind-down from commands, but hold it separately
            filtered = [cmd for cmd in commands if not isinstance(cmd, WindDownCommand)]
            return StopOutranksResult(commands=filtered, held_wind_down=wind_down)

        # No conflict: return everything as-is
        return StopOutranksResult(commands=list(commands), held_wind_down=None)
