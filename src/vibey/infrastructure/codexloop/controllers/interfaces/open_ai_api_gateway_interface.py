# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `OpenAIApiGateway` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.codexloop.controllers.interfaces.endpoint_spec_interface import (
        EndpointSpecInterface,
    )


@runtime_checkable
class OpenAiApiGatewayInterface(Protocol):
    def invoke(
        self,
        method_path: str,
        *,
        provider: str = ...,
        base_url: str | None = ...,
        json_body: str | None = ...,
        json_file: Path | None = ...,
        raw: bool = ...,
        stream: bool = ...,
        max_items: int | None = ...,
        scalar_values: dict[str, Any] | None = ...,
        method: EndpointSpecInterface | None = ...,
    ) -> Any: ...

    def invoke_and_print(self, method_path: str, **options: Any) -> str: ...

    @staticmethod
    def default_gateway() -> OpenAiApiGatewayInterface: ...
