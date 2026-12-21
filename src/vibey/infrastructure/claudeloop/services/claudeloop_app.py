# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Any

from vibey.infrastructure.claudeloop.models.chat_update import ChatUpdate
from vibey.infrastructure.claudeloop.services.interfaces.claudeloop_app_interface import (
    ClaudeloopAppInterface,
)


class ClaudeloopApp(ClaudeloopAppInterface):
    """Textual StreamApp — multi-pane live / follow / replay UI.

    Left pane is a continuous realtime AI chat log (prompts + streamed tokens).
    Prompts are never cleared or cropped for display: event payloads carry full
    ``text``, and each new turn appends rather than wiping the panel.
    """

    @staticmethod
    def _payload_text(payload: dict[str, Any]) -> str:
        """Prefer full ``text``; fall back to ``preview`` for older event files."""
        text = payload.get("text")
        if isinstance(text, str) and text:
            return text
        preview = payload.get("preview")
        return str(preview) if preview is not None else ""

    @staticmethod
    def chat_update_for_record(
        record: dict[str, Any],
        *,
        saw_delta: bool = False,
        clear_on_prompt: bool = False,
    ) -> ChatUpdate:
        """Map an events.jsonl record to chat-pane updates.

        ``clear_on_prompt`` is only for replay turn-jump navigation. Live/follow
        keep a continuous transcript (clear_on_prompt=False).
        """
        et = record.get("event_type")
        payload = record.get("payload") or {}
        if not isinstance(payload, dict):
            payload = {}
        update = ChatUpdate(saw_delta=saw_delta, header_dirty=True)

        if et == "chatter.delta":
            text = str(payload.get("text") or "")
            if text:
                update.assistant_lines.append(text)
            update.saw_delta = True
        elif et == "chatter.prompt":
            update.clear = clear_on_prompt
            update.saw_delta = False
            body = ClaudeloopApp._payload_text(payload)
            update.assistant_lines.append(f"\n[dim]── prompt ──[/dim]\n{body}\n\n")
        elif et == "chatter.assistant":
            if saw_delta:
                return update
            body = ClaudeloopApp._payload_text(payload)
            if body:
                update.assistant_lines.append(body)
                if not body.endswith("\n"):
                    update.assistant_lines.append("\n")
            update.saw_delta = True
        elif et == "chatter.tool":
            name = payload.get("name") or "tool"
            preview = ClaudeloopApp._payload_text(payload) or payload.get("preview") or ""
            update.tool_lines.append(f"{name}: {preview}")
        return update
