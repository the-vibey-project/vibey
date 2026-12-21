# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Operator use cases for mid-run control — port-shaped, no infrastructure imports."""

from __future__ import annotations

from dataclasses import dataclass

from vibey.application.claudeloop.services.interfaces.enqueue_result_interface import (
    EnqueueResultInterface,
)
from vibey.application.runners.services.interfaces.control_inbox_interface import (
    ControlInboxInterface,
)
from vibey.domain.claudeloop.models.approve_tool_command import ApproveToolCommand
from vibey.domain.claudeloop.models.deny_tool_command import DenyToolCommand
from vibey.domain.claudeloop.models.prompt_deferred_command import PromptDeferredCommand
from vibey.domain.claudeloop.models.prompt_now_command import PromptNowCommand
from vibey.domain.claudeloop.models.resource_mutate_command import ResourceMutateCommand
from vibey.domain.claudeloop.models.response_feedback_command import ResponseFeedbackCommand
from vibey.domain.claudeloop.models.response_retry_command import ResponseRetryCommand
from vibey.domain.claudeloop.models.set_cwd_command import SetCwdCommand
from vibey.domain.claudeloop.models.set_effort_command import SetEffortCommand
from vibey.domain.claudeloop.models.set_model_command import SetModelCommand
from vibey.domain.claudeloop.models.set_permission_mode_command import SetPermissionModeCommand
from vibey.domain.claudeloop.models.set_preset_command import SetPresetCommand
from vibey.domain.claudeloop.models.slash_command import SlashCommand
from vibey.domain.claudeloop.models.stop_command import StopCommand
from vibey.domain.claudeloop.models.wind_down_command import WindDownCommand
from vibey.domain.claudeloop.services.control import Control


@dataclass(frozen=True, slots=True)
class EnqueueResult(EnqueueResultInterface):
    run_id: str
    command_type: str

    @staticmethod
    def request_wind_down(
        inbox: ControlInboxInterface[Control.ControlCommand],
        *,
        reason: str = "operator",
        run_id: str,
    ) -> EnqueueResult:
        inbox.enqueue(WindDownCommand(reason=reason))
        return EnqueueResult(run_id=run_id, command_type="wind_down")

    @staticmethod
    def request_stop(
        inbox: ControlInboxInterface[Control.ControlCommand], *, run_id: str
    ) -> EnqueueResult:
        inbox.enqueue(StopCommand())
        return EnqueueResult(run_id=run_id, command_type="stop")

    @staticmethod
    def request_prompt(
        inbox: ControlInboxInterface[Control.ControlCommand],
        text: str,
        *,
        immediate: bool,
        run_id: str,
    ) -> EnqueueResult:
        command: Control.ControlCommand = (
            PromptNowCommand(text=text) if immediate else PromptDeferredCommand(text=text)
        )
        inbox.enqueue(command)
        return EnqueueResult(
            run_id=run_id,
            command_type="prompt_now" if immediate else "prompt_deferred",
        )

    @staticmethod
    def request_set_model(
        inbox: ControlInboxInterface[Control.ControlCommand], model: str, *, run_id: str
    ) -> EnqueueResult:
        inbox.enqueue(SetModelCommand(model=model))
        return EnqueueResult(run_id=run_id, command_type="set_model")

    @staticmethod
    def request_set_effort(
        inbox: ControlInboxInterface[Control.ControlCommand], effort: str, *, run_id: str
    ) -> EnqueueResult:
        inbox.enqueue(SetEffortCommand(effort=effort))
        return EnqueueResult(run_id=run_id, command_type="set_effort")

    @staticmethod
    def request_set_preset(
        inbox: ControlInboxInterface[Control.ControlCommand], preset: str, *, run_id: str
    ) -> EnqueueResult:
        inbox.enqueue(SetPresetCommand(preset=preset))
        return EnqueueResult(run_id=run_id, command_type="set_preset")

    @staticmethod
    def request_set_permission_mode(
        inbox: ControlInboxInterface[Control.ControlCommand], mode: str, *, run_id: str
    ) -> EnqueueResult:
        inbox.enqueue(SetPermissionModeCommand(mode=mode))
        return EnqueueResult(run_id=run_id, command_type="set_permission_mode")

    @staticmethod
    def request_set_cwd(
        inbox: ControlInboxInterface[Control.ControlCommand], path: str, *, run_id: str
    ) -> EnqueueResult:
        inbox.enqueue(SetCwdCommand(path=path))
        return EnqueueResult(run_id=run_id, command_type="set_cwd")

    @staticmethod
    def request_slash(
        inbox: ControlInboxInterface[Control.ControlCommand], text: str, *, run_id: str
    ) -> EnqueueResult:
        inbox.enqueue(SlashCommand(text=text))
        return EnqueueResult(run_id=run_id, command_type="slash")

    @staticmethod
    def request_tool_decision(
        inbox: ControlInboxInterface[Control.ControlCommand],
        request_id: str,
        *,
        allow: bool,
        reason: str = "",
        run_id: str,
    ) -> EnqueueResult:
        if allow:
            inbox.enqueue(ApproveToolCommand(request_id=request_id))
            return EnqueueResult(run_id=run_id, command_type="approve_tool")
        inbox.enqueue(DenyToolCommand(request_id=request_id, reason=reason or "denied by operator"))
        return EnqueueResult(run_id=run_id, command_type="deny_tool")

    @staticmethod
    def request_resource_mutate(
        inbox: ControlInboxInterface[Control.ControlCommand],
        *,
        action: str,
        kind: str,
        value: str,
        name: str | None = None,
        run_id: str,
    ) -> EnqueueResult:
        inbox.enqueue(ResourceMutateCommand(action=action, kind=kind, value=value, name=name))
        return EnqueueResult(run_id=run_id, command_type="resource_mutate")

    @staticmethod
    def request_response_feedback(
        inbox: ControlInboxInterface[Control.ControlCommand],
        verdict: str,
        *,
        note: str = "",
        run_id: str,
    ) -> EnqueueResult:
        inbox.enqueue(ResponseFeedbackCommand(verdict=verdict, note=note))
        return EnqueueResult(run_id=run_id, command_type="response_feedback")

    @staticmethod
    def request_response_retry(
        inbox: ControlInboxInterface[Control.ControlCommand], *, run_id: str
    ) -> EnqueueResult:
        inbox.enqueue(ResponseRetryCommand())
        return EnqueueResult(run_id=run_id, command_type="response_retry")
