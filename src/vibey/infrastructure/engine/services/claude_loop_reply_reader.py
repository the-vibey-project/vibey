# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every DESIGN and DECOMPOSE session is asked and read here.

A reply that cannot be read is kept as plain text, and the model is told once what was wrong
and shown what it said, so it can put it right without doing the work again. A second
unreadable reply stops the job for a person: retrying the same way costs the same again.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from uuid import uuid4

from vibey.application.engine.contracts.run_spec import RunSpec
from vibey.application.engine.models.model_reply_unreadable import ModelReplyUnreadable
from vibey.domain.engine.services.interfaces.model_reply_interface import ModelReplyInterface
from vibey.domain.engine.services.model_reply import ModelReply
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.interfaces.bounded_claude_loop_interface import (
    BoundedClaudeLoopInterface,
)
from vibey.infrastructure.engine.services.interfaces.claude_loop_reply_reader_interface import (
    ClaudeLoopReplyReaderInterface,
)


class ClaudeLoopReplyReader(ClaudeLoopReplyReaderInterface):
    def __init__(
        self,
        process: BoundedClaudeLoopInterface,
        *,
        reply: ModelReplyInterface | None = None,
    ) -> None:
        self._process = process
        self._reply = reply or ModelReply(ClaudeloopLocalDescriptors.CLAUDELOOP.done_marker)

    async def ask(self, spec: RunSpec, *, web_search: bool = False) -> dict[str, object]:
        first = await self._process.run(spec, web_search=web_search)
        try:
            return self._reply.object(first.response)
        except ValueError as exc:
            reason = str(exc)
            kept = self._process.keep_reply(spec.worktree_path, first)
        second = await self._process.run(
            replace(spec, run_id=uuid4(), prompt=self._correction(spec, reason, first.response)),
            web_search=web_search,
        )
        try:
            return self._reply.object(second.response)
        except ValueError as exc:
            raise self._unreadable(
                str(exc), kept, self._process.keep_reply(spec.worktree_path, second)
            ) from exc

    @staticmethod
    def _correction(spec: RunSpec, reason: str, reply: str) -> str:
        return (
            f"{spec.prompt}\n\nYou already answered this, and your reply could not be read: "
            f"{reason}. Do not redo the work. Send the same answer again as one JSON object "
            "with no text before it, and nothing after it except the completion lines you "
            f"were asked to end with.\n\nYour previous reply:\n{reply}"
        )

    @staticmethod
    def _unreadable(reason: str, first: Path, second: Path) -> ModelReplyUnreadable:
        return ModelReplyUnreadable(
            f"{reason}. The model was told what was wrong and its second reply could not be "
            f"read either. Both replies are kept: {first} and {second}"
        )
