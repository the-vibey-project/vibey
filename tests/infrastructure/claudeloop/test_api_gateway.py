# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Unit tests for AnthropicApiGateway helpers and invoke edge cases."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

import pytest

from tests.fakes.claudeloop_api import InMemoryAnthropicClient
from vibey.infrastructure.claudeloop.controllers.anthropic_api_gateway import AnthropicApiGateway
from vibey.infrastructure.claudeloop.controllers.discovered_method import DiscoveredMethod


@dataclass
class _Model:
    value: str

    def model_dump(self) -> dict[str, str]:
        return {"value": self.value}


class _Stream:
    def read(self) -> bytes:
        return b"chunk"


class _Page:
    def __init__(
        self, data: list[Any], *, has_more: bool, next_data: list[Any] | None = None
    ) -> None:
        self.data = data
        self.has_more = has_more
        self._next_data = next_data or []

    def get_next_page(self) -> _Page:
        return _Page(self._next_data, has_more=False)


def test_serialize_model_dump_stream_and_nested_containers() -> None:
    assert AnthropicApiGateway._serialize(_Model("x")) == {"value": "x"}
    assert AnthropicApiGateway._serialize(_Stream()) == {"stream": "<streaming response>"}
    assert AnthropicApiGateway._serialize([_Model("a"), {"k": _Model("b")}]) == [
        {"value": "a"},
        {"k": {"value": "b"}},
    ]
    assert AnthropicApiGateway._serialize(7) == 7


def test_collect_paginated_honors_max_items_across_pages() -> None:
    first = _Page(["a", "b"], has_more=True, next_data=["c", "d", "e"])
    assert AnthropicApiGateway._collect_paginated(first, max_items=3) == ["a", "b", "c"]
    first_again = _Page(["a", "b"], has_more=True, next_data=["c", "d"])
    assert AnthropicApiGateway._collect_paginated(first_again, max_items=None) == [
        "a",
        "b",
        "c",
        "d",
    ]


def test_invoke_rejects_method_outside_provider_surface() -> None:
    gateway = AnthropicApiGateway()
    method = DiscoveredMethod(
        path="models.list",
        resource_path=("models",),
        method_name="list",
        qualname="models.list",
        is_local_helper=False,
        is_list=True,
    )
    with pytest.raises(ValueError, match="not available for provider"):
        gateway.invoke("models.list", provider="bedrock", method=method)


def test_navigate_resource() -> None:
    from types import SimpleNamespace

    # Create nested mock client structure
    client = SimpleNamespace()
    client.messages = SimpleNamespace()
    client.messages.create = lambda: "created"

    result = AnthropicApiGateway._navigate_resource(client, ("messages",))
    assert hasattr(result, "create")
    assert result.create() == "created"

    result_nested = AnthropicApiGateway._navigate_resource(client, ("messages", "create"))
    assert result_nested() == "created"


def test_collect_paginated_stops_early_when_max_items_reached() -> None:
    """Cover the break statement when max_items is hit mid-page."""
    first = _Page(["a", "b"], has_more=True, next_data=["c"])
    # Request only 2 items, should stop before fetching next page
    result = AnthropicApiGateway._collect_paginated(first, max_items=2)
    assert result == ["a", "b"]


def test_collect_paginated_with_data_attribute_none() -> None:
    """Cover the 'or []' fallback when page.data is None."""

    class _PageNone:
        data = None
        has_more = False

    result = AnthropicApiGateway._collect_paginated(_PageNone(), max_items=None)
    assert result == []


def _method(path: str, *, is_list: bool = False) -> DiscoveredMethod:
    head, _, name = path.rpartition(".")
    return DiscoveredMethod(
        path=path,
        resource_path=tuple(head.split(".")),
        method_name=name,
        qualname=path,
        is_local_helper=False,
        is_list=is_list,
    )


def _gateway(
    client: InMemoryAnthropicClient, **options: Any
) -> tuple[AnthropicApiGateway, list[str]]:
    providers: list[str] = []

    def factory(provider: str) -> InMemoryAnthropicClient:
        providers.append(provider)
        return client

    return AnthropicApiGateway(client_factory=factory, **options), providers


def test_invoke_with_method_none_auto_discovers() -> None:
    client = InMemoryAnthropicClient({"messages.create": {"id": "msg_123"}})
    resolved: list[DiscoveredMethod] = []

    def resolver(method: DiscoveredMethod) -> Any:
        resolved.append(method)
        return DiscoveredMethod.resolve_callable(method)

    gateway, providers = _gateway(client, resolver=resolver)

    result = gateway.invoke("messages.create", method=None, json_body="{}")

    assert result == {"id": "msg_123"}
    assert [method.path for method in resolved] == ["messages.create"]
    assert providers == ["first-party"]


def test_invoke_sends_the_json_body_as_arguments() -> None:
    client = InMemoryAnthropicClient({"messages.create": {"id": "msg_456"}})
    gateway, _ = _gateway(client)

    result = gateway.invoke(
        "messages.create",
        method=_method("messages.create"),
        json_body='{"model": "claude-3-sonnet-20240620"}',
    )

    assert result == {"id": "msg_456"}
    assert client.calls == [("messages.create", {"model": "claude-3-sonnet-20240620"})]


def test_invoke_asks_the_payload_loader_for_the_body() -> None:
    client = InMemoryAnthropicClient({"messages.create": {}})
    asked: list[dict[str, Any]] = []

    def loader(**kwargs: Any) -> dict[str, Any]:
        asked.append(kwargs)
        return {}

    gateway, _ = _gateway(client, payload_loader=loader)

    gateway.invoke("messages.create", method=_method("messages.create"), json_body="{}")

    assert asked == [{"inline": "{}", "json_file": None}]


def test_invoke_with_raw_response() -> None:
    client = InMemoryAnthropicClient({"messages.with_raw_response.create": {"raw": True}})
    gateway, _ = _gateway(client)

    result = gateway.invoke("messages.create", method=_method("messages.create"), raw=True)

    assert result == {"raw": True}


def test_invoke_with_streaming_response() -> None:
    client = InMemoryAnthropicClient({"messages.with_streaming_response.create": {"stream": True}})
    gateway, _ = _gateway(client)

    result = gateway.invoke("messages.create", method=_method("messages.create"), stream=True)

    assert result == {"stream": True}


def test_invoke_with_pagination() -> None:
    first_page = _Page(["item1", "item2"], has_more=True, next_data=["item3"])
    client = InMemoryAnthropicClient({"models.list": first_page})
    gateway, _ = _gateway(client)

    result = gateway.invoke("models.list", method=_method("models.list", is_list=True), max_items=2)

    assert result == ["item1", "item2"]


def _print_of(reply: Any, **options: Any) -> str:
    gateway, _ = _gateway(InMemoryAnthropicClient({"messages.create": reply}))
    return gateway.invoke_and_print("messages.create", json_body="{}", **options)


def test_invoke_and_print_with_regular_result() -> None:
    parsed = json.loads(_print_of({"id": "msg_789", "content": "Hello"}))

    assert parsed == {"id": "msg_789", "content": "Hello"}


def test_invoke_and_print_with_streaming_result() -> None:
    client = InMemoryAnthropicClient({"messages.with_streaming_response.create": _Stream()})
    gateway, _ = _gateway(client)

    result = gateway.invoke_and_print("messages.create", json_body="{}", stream=True)

    assert result == "chunk"


def test_invoke_and_print_with_a_text_stream() -> None:
    class _TextStream:
        def read(self) -> str:
            return "text data"

    assert _print_of(_TextStream()) == "text data"


def test_an_unscripted_method_is_not_there() -> None:
    client = InMemoryAnthropicClient({"messages.create": {}})

    with pytest.raises(AttributeError, match="messages.delete"):
        client.messages.delete  # noqa: B018
    with pytest.raises(AttributeError):
        client._private  # noqa: B018
