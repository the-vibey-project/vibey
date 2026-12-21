# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.idempotency_class import IdempotencyClass
from vibey.domain.engine.models.not_found import NotFound
from vibey.domain.engine.models.param_spec import ParamSpec
from vibey.domain.engine.models.reply_mode import ReplyMode
from vibey.domain.engine.models.result_kind import ResultKind
from vibey.domain.engine.models.surface_name import SurfaceName


@dataclass(slots=True, frozen=True)
class OperationSpec:
    """One operation on one surface. `operation` is the port method's name."""

    surface: SurfaceName
    operation: str
    params: tuple[ParamSpec, ...]
    reply: ReplyMode
    idempotency: IdempotencyClass
    result: ResultKind
    not_found: NotFound = NotFound.NONE
    accepts_key: bool = False
    result_sensitive: bool = False

    @property
    def is_read(self) -> bool:
        """Whether replaying it changes nothing."""
        return self.idempotency is IdempotencyClass.READ

    @property
    def is_send(self) -> bool:
        """Whether the lane only accepts it and the effect happens after."""
        return self.reply is ReplyMode.ACCEPT
