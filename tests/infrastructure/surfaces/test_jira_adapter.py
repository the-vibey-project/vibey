# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The declared-only Jira relay (#1511): requests, errors, idempotency, and never a default."""

from __future__ import annotations

import ast
import base64
import urllib.error
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from tests.fakes.http import InMemoryHttpServer
from vibey.domain.engine.models.project_config import ProjectConfig
from vibey.domain.engine.models.tracker_config import TrackerConfig
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.domain.engine.services.config import Config
from vibey.infrastructure.engine.services.direct_surface_factory import DirectSurfaceFactory
from vibey.infrastructure.engine.services.interfaces.jira_tracker_adapter_interface import (
    JiraTrackerAdapterInterface,
)
from vibey.infrastructure.engine.services.jira_tracker_adapter import JiraTrackerAdapter
from vibey.infrastructure.engine.services.plane_tracker_adapter import PlaneTrackerAdapter

BASE = "https://jira.test"
ISSUE = f"{BASE}/rest/api/2/issue"
SEARCH = f"{BASE}/rest/api/2/search"


def _adapter(server: InMemoryHttpServer, **kwargs: object) -> JiraTrackerAdapter:
    values: dict[str, object] = {
        "base_url": f"{BASE}/",
        "project_key": "VIB",
        "token": "t",
        "auth_scheme": "bearer",
        "opener": server,
    }
    values.update(kwargs)
    return JiraTrackerAdapter(**values)  # type: ignore[arg-type]


async def test_create_posts_the_issue_and_returns_its_key() -> None:
    server = InMemoryHttpServer()
    server.route("POST", ISSUE, status=201, body={"key": "VIB-1"})

    assert await _adapter(server, issue_type="Bug").create_ticket("title", "text") == "VIB-1"

    assert server.json(0) == {
        "fields": {
            "project": {"key": "VIB"},
            "summary": "title",
            "description": "text",
            "issuetype": {"name": "Bug"},
        }
    }
    assert server.requests[0].headers["authorization"] == "Bearer t"
    assert server.requests[0].timeout == Config.DEFAULT_SURFACE_ADAPTER_TIMEOUT_SECONDS


async def test_basic_auth_encodes_the_user_and_token() -> None:
    server = InMemoryHttpServer()
    server.route("POST", ISSUE, status=201, body={"key": "VIB-1"})

    await _adapter(server, auth_scheme="basic", username="me").create_ticket("t", "d")

    expected = "Basic " + base64.b64encode(b"me:t").decode()
    assert server.requests[0].headers["authorization"] == expected


async def test_a_key_is_searched_first_then_labelled_on_the_new_issue() -> None:
    server = InMemoryHttpServer()
    server.route_prefix("GET", SEARCH, body={"issues": []})
    server.route("POST", ISSUE, status=201, body={"key": "VIB-1"})

    await _adapter(server).create_ticket("t", "d", idempotency_key="job 7/attempt")

    labels = server.json(1)["fields"]["labels"]  # type: ignore[index]
    assert len(labels) == 1 and labels[0].startswith("vibey-key-") and " " not in labels[0]
    jql = parse_qs(urlsplit(server.requests[0].url).query)["jql"][0]
    assert jql == f'project = "VIB" AND labels = "{labels[0]}"'


async def test_a_key_already_on_an_issue_creates_nothing() -> None:
    server = InMemoryHttpServer()
    server.route_prefix("GET", SEARCH, body={"issues": [{"key": "VIB-9"}]})

    assert await _adapter(server).create_ticket("t", "d", idempotency_key="k") == "VIB-9"
    assert len(server.requests) == 1


async def test_status_is_the_status_name_of_the_quoted_issue() -> None:
    server = InMemoryHttpServer()
    server.route(
        "GET", f"{ISSUE}/a%2Fb?fields=status", body={"fields": {"status": {"name": "Done"}}}
    )

    assert await _adapter(server).get_ticket_status("a/b") == "Done"


async def test_an_unknown_issue_is_a_key_error() -> None:
    server = InMemoryHttpServer()
    server.route("GET", f"{ISSUE}/VIB-404?fields=status", status=404)

    with pytest.raises(KeyError, match="VIB-404"):
        await _adapter(server).get_ticket_status("VIB-404")


@pytest.mark.parametrize("operation", ["create", "search", "status"])
async def test_other_http_errors_are_runtime_errors(operation: str) -> None:
    server = InMemoryHttpServer()
    server.route("POST", ISSUE, status=401)
    server.route_prefix("GET", SEARCH, status=401)
    server.route("GET", f"{ISSUE}/VIB-1?fields=status", status=401)
    adapter = _adapter(server)

    with pytest.raises(RuntimeError, match="Jira API error 401"):
        if operation == "create":
            await adapter.create_ticket("t", "d")
        elif operation == "search":
            await adapter.create_ticket("t", "d", idempotency_key="k")
        else:
            await adapter.get_ticket_status("VIB-1")


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"auth_scheme": "digest"}, "auth_scheme"),
        ({"auth_scheme": "basic"}, "username"),
        ({"timeout": 0}, "timeout"),
    ],
)
def test_a_bad_declaration_is_refused(overrides: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        _adapter(InMemoryHttpServer(), **overrides)


def test_the_adapter_satisfies_its_interface() -> None:
    assert isinstance(_adapter(InMemoryHttpServer()), JiraTrackerAdapterInterface)


def test_plane_stays_the_default_and_nothing_selects_jira() -> None:
    config = VibeyConfig(
        project=ProjectConfig(name="demo"),
        tracker=TrackerConfig(url=BASE, token="t", workspace_slug="w", project_id="p"),
    )

    assert isinstance(DirectSurfaceFactory(config=config).tracker(), PlaneTrackerAdapter)

    source = Path(__file__).parents[3] / "src" / "vibey"
    importers = [
        path.name
        for path in source.rglob("*.py")
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.ImportFrom)
        and (node.module or "").endswith(".jira_tracker_adapter")
    ]
    assert importers == []


async def test_an_unreachable_jira_is_a_runtime_error() -> None:
    def refuse(request: object, *, timeout: float) -> object:
        raise urllib.error.URLError("connection refused")

    adapter = _adapter(InMemoryHttpServer(), opener=refuse)

    with pytest.raises(RuntimeError, match="Jira unreachable: connection refused"):
        await adapter.get_ticket_status("VIB-1")


async def test_a_create_answer_without_a_key_is_a_runtime_error() -> None:
    server = InMemoryHttpServer()
    server.route("POST", ISSUE, status=201, body={"id": "10000"})

    with pytest.raises(RuntimeError, match="returned no key"):
        await _adapter(server).create_ticket("t", "d")


@pytest.mark.parametrize("body", [{}, {"fields": {}}, {"fields": {"status": {}}}])
async def test_a_status_the_answer_does_not_state_is_unknown(body: dict[str, object]) -> None:
    server = InMemoryHttpServer()
    server.route("GET", f"{ISSUE}/VIB-1?fields=status", body=body)

    assert await _adapter(server).get_ticket_status("VIB-1") == "unknown"


@pytest.mark.parametrize("url", ["", "jira.test", "file:///etc"])
def test_a_base_url_that_is_not_http_is_refused(url: str) -> None:
    with pytest.raises(ValueError, match="http"):
        _adapter(InMemoryHttpServer(), base_url=url)
