# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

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
from vibey.domain.claudeloop.services.interfaces.control_interface import ControlInterface


class Control(ControlInterface):
    """Operator control commands delivered mid-run via the control-plane inbox.

    These are pure ADTs — the runner applies them; infrastructure only serializes
    them to/from the run directory inbox."""

    ControlCommand = (
        StopCommand
        | WindDownCommand
        | PromptNowCommand
        | PromptDeferredCommand
        | SetModelCommand
        | SetEffortCommand
        | SetPresetCommand
        | SetPermissionModeCommand
        | SetCwdCommand
        | SlashCommand
        | ApproveToolCommand
        | DenyToolCommand
        | ResourceMutateCommand
        | ResponseFeedbackCommand
        | ResponseRetryCommand
    )

    @staticmethod
    def stop_outranks(commands: list[Control.ControlCommand]) -> list[Control.ControlCommand]:
        """Normalize a poll batch: if any Stop is present, only Stop remains.

        Latest of each other kind wins within the batch. A Stop also outranks a
        WindDown -- someone who asked to stop now should not be made to wait for a
        natural break because a wind-down happened to arrive in the same batch.
        """
        if any(isinstance(c, StopCommand) for c in commands):
            return [StopCommand()]
        wind_downs = [c for c in commands if isinstance(c, WindDownCommand)]
        if wind_downs:
            return [wind_downs[-1]]

        def _last(cls: type) -> list[Control.ControlCommand]:
            items = [c for c in commands if isinstance(c, cls)]
            return [items[-1]] if items else []

        result: list[Control.ControlCommand] = []
        result.extend(_last(PromptNowCommand))
        result.extend(_last(PromptDeferredCommand))
        result.extend(_last(SetPresetCommand))
        result.extend(_last(SetModelCommand))
        result.extend(_last(SetEffortCommand))
        result.extend(_last(SetPermissionModeCommand))
        result.extend(_last(SetCwdCommand))
        result.extend(_last(SlashCommand))
        result.extend(_last(ResponseRetryCommand))
        result.extend(_last(ResponseFeedbackCommand))
        # Keep all tool approve/deny and resource mutations in order (last-write still
        # applies per request_id / kind via runner application).
        for c in commands:
            if isinstance(c, (ApproveToolCommand, DenyToolCommand, ResourceMutateCommand)):
                result.append(c)
        return result
