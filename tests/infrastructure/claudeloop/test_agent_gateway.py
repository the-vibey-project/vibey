# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for infrastructure/agent/gateway.py — ClaudeAgentGateway + ClaudeCapacityProbe.

The SDK client is an in-memory fake handed to the gateway and the probe.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from claude_agent_sdk import ResultMessage, StreamEvent

from tests.fakes.claudeloop_sdk import InMemorySdkClient, InMemorySdkClientFactory
from vibey.domain.claudeloop.services.applied_capabilities import AppliedCapabilities
from vibey.infrastructure.claudeloop.services.claude_agent_gateway import ClaudeAgentGateway
from vibey.infrastructure.claudeloop.services.claude_capacity_probe import ClaudeCapacityProbe


def _result(**fields):
    base = {
        "subtype": "success",
        "duration_ms": 1,
        "duration_api_ms": 1,
        "is_error": False,
        "num_turns": 1,
        "session_id": "sess",
        "total_cost_usd": 0.0,
        "result": "done",
    }
    base.update(fields)
    return ResultMessage(**base)


def _stream(event):
    return StreamEvent(uuid="u1", session_id="sess", event=event)


def _wired(*messages, **kwargs):
    client = InMemorySdkClient(messages)
    return _make_gateway(client_factory=InMemorySdkClientFactory(client), **kwargs), client


_PENDING = {
    "type": "tool.approval_needed",
    "request_id": "req-1",
    "tool_name": "Bash",
    "input_summary": "{}",
    "timeout_seconds": 30.0,
}


def _make_gateway(**kwargs):
    defaults = {"cwd": "/tmp/test"}
    defaults.update(kwargs)
    return ClaudeAgentGateway(**defaults)


class TestClaudeAgentGatewayInit:
    def test_defaults(self) -> None:
        gw = _make_gateway()
        assert gw._cwd == "/tmp/test"
        assert gw._client is None
        assert gw._session_id is None
        assert gw._resume is None
        assert gw._model is None
        assert gw._effort is None
        assert gw._add_dirs == []
        assert gw._plugins == []
        assert gw._mcp_servers == {}
        assert gw._allowed_tools == []
        assert gw._delta_seq == 0

    def test_with_all_params(self) -> None:
        gw = _make_gateway(
            session_id="s1",
            resume="r1",
            continue_conversation=True,
            max_turns=10,
            max_budget_usd=5.0,
            retry_watchdog=True,
            model="claude-sonnet",
            effort="high",
            on_event=lambda e: None,
            max_buffer_size=1024,
            include_partial_messages=True,
            add_dirs=["/a", "/b"],
            skills=["sk1"],
            plugins=["p1"],
            mcp_servers={"s": {"url": "http://x"}},
            system_prompt_append="extra",
            allowed_tools=["Bash"],
            tool_approval_timeout=60.0,
        )
        assert gw._session_id == "s1"
        assert gw._resume == "r1"
        assert gw._continue_conversation is True
        assert gw._max_turns == 10
        assert gw._model == "claude-sonnet"
        assert gw._effort == "high"
        assert gw._add_dirs == ["/a", "/b"]
        assert gw._plugins == ["p1"]
        assert gw._mcp_servers == {"s": {"url": "http://x"}}
        assert gw._allowed_tools == ["Bash"]


class TestSetEventListener:
    def test_set_listener(self) -> None:
        gw = _make_gateway()

        def fn(e):
            return None

        gw.set_event_listener(fn)
        assert gw._on_event is fn

    def test_set_none(self) -> None:
        gw = _make_gateway(on_event=lambda e: None)
        gw.set_event_listener(None)
        assert gw._on_event is None


class TestResolveToolApproval:
    def test_delegates_to_gate(self) -> None:
        gw = _make_gateway()
        result = gw.resolve_tool_approval("req-1", allow=True)
        assert isinstance(result, bool)


class TestSetProfile:
    @pytest.mark.asyncio
    async def test_no_op_when_same(self) -> None:
        gw = _make_gateway(model="claude-sonnet", effort="high")
        from vibey.domain.claudeloop.models.model_effort_profile import ModelEffortProfile

        profile = ModelEffortProfile(model="claude-sonnet", effort="high")
        gw._client = InMemorySdkClient()
        await gw.set_profile(profile)
        # Client should still be set (not reconnected)
        assert gw._client is not None

    @pytest.mark.asyncio
    async def test_reconnects_when_changed(self) -> None:
        gw = _make_gateway(model="claude-sonnet", effort="high")
        from vibey.domain.claudeloop.models.model_effort_profile import ModelEffortProfile

        profile = ModelEffortProfile(model="claude-opus", effort="max")
        client = InMemorySdkClient()
        gw._client = client
        await gw.set_profile(profile)
        assert gw._model == "claude-opus"
        assert gw._effort == "max"
        assert client.disconnects == 1
        assert gw._client is None


class TestSetPermissionMode:
    @pytest.mark.asyncio
    async def test_no_op_when_same(self) -> None:
        gw = _make_gateway(permission_mode="bypass")
        gw._client = InMemorySdkClient()
        await gw.set_permission_mode("bypass")
        assert gw._client is not None

    @pytest.mark.asyncio
    async def test_reconnects_when_changed(self) -> None:
        gw = _make_gateway(permission_mode="bypass")
        client = InMemorySdkClient()
        gw._client = client
        await gw.set_permission_mode("plan")
        assert client.disconnects == 1
        assert gw._client is None


class TestSetCwd:
    @pytest.mark.asyncio
    async def test_no_op_when_same(self) -> None:
        gw = _make_gateway(cwd="/tmp/test")
        gw._client = InMemorySdkClient()
        await gw.set_cwd("/tmp/test")
        assert gw._client is not None

    @pytest.mark.asyncio
    async def test_reconnects_when_changed(self) -> None:
        gw = _make_gateway(cwd="/tmp/test")
        client = InMemorySdkClient()
        gw._client = client
        await gw.set_cwd("/tmp/other")
        assert gw._cwd == "/tmp/other"
        assert client.disconnects == 1
        assert gw._client is None


class TestSetSessionResources:
    @pytest.mark.asyncio
    async def test_no_change(self) -> None:
        gw = _make_gateway(add_dirs=["/a"], plugins=["p1"])
        gw._client = InMemorySdkClient()
        await gw.set_session_resources(add_dirs=["/a"], plugins=["p1"])
        # No reconnect if nothing changed
        assert gw._client is not None

    @pytest.mark.asyncio
    async def test_add_dirs_changed(self) -> None:
        gw = _make_gateway(add_dirs=["/a"])
        client = InMemorySdkClient()
        gw._client = client
        await gw.set_session_resources(add_dirs=["/a", "/b"])
        assert gw._add_dirs == ["/a", "/b"]
        assert client.disconnects == 1

    @pytest.mark.asyncio
    async def test_skills_changed(self) -> None:
        gw = _make_gateway(skills=["s1"])
        client = InMemorySdkClient()
        gw._client = client
        await gw.set_session_resources(skills=["s1", "s2"])
        assert gw._skills == ["s1", "s2"]
        assert client.disconnects == 1

    @pytest.mark.asyncio
    async def test_plugins_changed(self) -> None:
        gw = _make_gateway(plugins=["p1"])
        client = InMemorySdkClient()
        gw._client = client
        await gw.set_session_resources(plugins=["p1", "p2"])
        assert gw._plugins == ["p1", "p2"]
        assert client.disconnects == 1

    @pytest.mark.asyncio
    async def test_mcp_servers_changed(self) -> None:
        gw = _make_gateway()
        client = InMemorySdkClient()
        gw._client = client
        await gw.set_session_resources(mcp_servers={"new": {"url": "http://x"}})
        assert gw._mcp_servers == {"new": {"url": "http://x"}}
        assert client.disconnects == 1

    @pytest.mark.asyncio
    async def test_system_prompt_changed(self) -> None:
        gw = _make_gateway(system_prompt_append="old")
        client = InMemorySdkClient()
        gw._client = client
        await gw.set_session_resources(system_prompt_append="new")
        assert gw._system_prompt_append == "new"
        assert client.disconnects == 1

    @pytest.mark.asyncio
    async def test_allowed_tools_changed(self) -> None:
        gw = _make_gateway(allowed_tools=["Bash"])
        client = InMemorySdkClient()
        gw._client = client
        await gw.set_session_resources(allowed_tools=["Bash", "Read"])
        assert gw._allowed_tools == ["Bash", "Read"]
        assert client.disconnects == 1

    @pytest.mark.asyncio
    async def test_a_mid_run_resource_change_keeps_every_snapshot_capability(self) -> None:
        """`claudeloop attach`, `skill` or `connector` replaces the session's own resources
        wholesale; the snapshot is held for the session's life and applied on every connect, so
        nothing it gave is dropped (Review Focus 1)."""
        applied = AppliedCapabilities(
            digest="sha256:" + "0f" * 32,
            plugin_dirs=("/runs/r1/plugins/alpha",),
            skills=("alpha:review",),
            mcp_servers={"docs": {"type": "http", "url": "https://example.invalid/mcp"}},
            disallowed_tools=AppliedCapabilities.CLAUDE_BUILTIN_WEB_TOOLS,
            add_dirs=("/inputs/one",),
            system_prompt_append="",
            notices=(),
        )
        gw = _make_gateway(
            applied=applied,
            plugins=["/mine/plugin"],
            skills=["mine:skill"],
            mcp_servers={"mine": {"type": "http", "url": "https://mine.invalid"}},
            add_dirs=["/mine/folder"],
        )
        client = InMemorySdkClient()
        gw._client = client
        await gw.set_session_resources(plugins=[], skills=None, mcp_servers={}, add_dirs=[])
        assert client.disconnects == 1
        options = gw._options()
        assert options.plugins == [{"type": "local", "path": "/runs/r1/plugins/alpha"}]
        assert options.skills == ["alpha:review", "mine:skill"]
        assert options.mcp_servers == {
            "docs": {"type": "http", "url": "https://example.invalid/mcp"}
        }
        assert options.add_dirs == [Path("/inputs/one")]
        assert options.disallowed_tools == ["WebSearch", "WebFetch"]
        assert options.setting_sources == []
        assert options.strict_mcp_config is True


class TestReconnect:
    @pytest.mark.asyncio
    async def test_reconnect_with_session_id(self) -> None:
        gw = _make_gateway(session_id="s1")
        client = InMemorySdkClient()
        gw._client = client
        await gw._reconnect()
        assert gw._resume == "s1"
        assert gw._continue_conversation is False
        assert client.disconnects == 1
        assert gw._client is None

    @pytest.mark.asyncio
    async def test_reconnect_without_session_id(self) -> None:
        gw = _make_gateway()
        client = InMemorySdkClient()
        gw._client = client
        await gw._reconnect()
        assert gw._continue_conversation is True
        assert client.disconnects == 1

    @pytest.mark.asyncio
    async def test_reconnect_no_client(self) -> None:
        gw = _make_gateway()
        assert (await gw._reconnect()) is None
        # No error when _client is None


class TestClose:
    @pytest.mark.asyncio
    async def test_close_with_client(self) -> None:
        gw = _make_gateway()
        client = InMemorySdkClient()
        gw._client = client
        await gw.close()
        assert client.disconnects == 1
        assert gw._client is None

    @pytest.mark.asyncio
    async def test_close_without_client(self) -> None:
        gw = _make_gateway()
        assert (await gw.close()) is None


class TestSendTurn:
    @pytest.mark.asyncio
    async def test_send_turn_connects_and_returns_outcome(self) -> None:
        gw, client = _wired(_result(session_id="sess-123"))

        await gw.send_turn("hello")

        assert client.connects == 1
        assert client.queries == ["hello"]
        assert gw._session_id == "sess-123"

    @pytest.mark.asyncio
    async def test_send_turn_emits_delta_events_with_seq(self) -> None:
        """A StreamEvent whose payload carries delta_text is enriched with
        chatter='delta' and a monotonic seq before reaching the listener."""
        events: list[dict[str, object]] = []
        gw, _ = _wired(
            _stream({"type": "content_block_delta", "delta": {"text": "hi"}}),
            _result(),
            on_event=events.append,
        )

        await gw.send_turn("hello")

        delta_events = [e for e in events if e.get("chatter") == "delta"]
        assert len(delta_events) == 1
        assert delta_events[0]["seq"] == 1
        assert delta_events[0]["delta_text"] == "hi"
        assert gw._delta_seq == 1

    @pytest.mark.asyncio
    async def test_send_turn_forwards_non_delta_events(self) -> None:
        """Events that aren't a StreamEvent-with-delta_text still reach the
        listener, just without the delta enrichment."""
        events: list[dict[str, object]] = []
        gw, _ = _wired(_result(session_id="sess-plain"), on_event=events.append)

        await gw.send_turn("hello")

        assert len(events) == 1
        assert events[0]["type"] == "ResultMessage"
        assert events[0]["session_id"] == "sess-plain"

    @pytest.mark.asyncio
    async def test_send_turn_keeps_prior_session_id_when_outcome_has_none(self) -> None:
        """outcome.session_id falsy -> the gateway's existing _session_id
        (e.g. from a prior turn) must not be clobbered with None."""
        gw, _ = _wired(_result(session_id=""), session_id="preexisting")

        await gw.send_turn("hello")

        assert gw._session_id == "preexisting"

    @pytest.mark.asyncio
    async def test_send_turn_drains_approval_events_mid_turn(self) -> None:
        """A tool.approval_needed event raised by can_use_tool() while a turn
        is streaming must reach the listener before the next message is fed,
        not just at connect time."""
        events: list[dict[str, object]] = []
        gw = _make_gateway(on_event=events.append)
        # Already connected, so _ensure_connected's own drain cannot be what picks
        # this up: the event is queued only once the turn is streaming.
        gw._client = InMemorySdkClient(
            [_result()], while_streaming=lambda: gw._approval._events.append(dict(_PENDING))
        )

        await gw.send_turn("hello")

        approval_events = [e for e in events if e.get("type") == "tool.approval_needed"]
        assert len(approval_events) == 1
        assert approval_events[0]["request_id"] == "req-1"


class TestEnsureConnected:
    @pytest.mark.asyncio
    async def test_builds_and_connects_one_client(self) -> None:
        gw, client = _wired()
        gw._approval.resolve("pre-1", allow=True)

        assert await gw._ensure_connected() is client
        assert client.connects == 1

    @pytest.mark.asyncio
    async def test_reuses_existing_client(self) -> None:
        gw = _make_gateway()
        client = InMemorySdkClient()
        gw._client = client

        assert await gw._ensure_connected() is client
        assert client.connects == 0

    @pytest.mark.asyncio
    async def test_flushes_pending_approval_needed_events_to_listener(self) -> None:
        """A tool.approval_needed event queued by can_use_tool (unlike
        resolve(), which never queues anything) must reach the listener the
        first time the gateway connects."""
        events: list[dict[str, object]] = []
        gw, _ = _wired(on_event=events.append)
        gw._approval._events.append(dict(_PENDING))

        await gw._ensure_connected()

        assert len(events) == 1
        assert events[0]["type"] == "tool.approval_needed"
        # Drained, not re-delivered on a later connect.
        assert gw._approval.drain_events() == []


class TestGatewayOnEventNonePartialBranches:
    """Cover partial branches where self._on_event is None."""

    @pytest.mark.asyncio
    async def test_ensure_connected_drains_without_listener(self) -> None:
        gw, _ = _wired()
        gw._approval._events.append(dict(_PENDING))

        await gw._ensure_connected()

        assert gw._approval.drain_events() == []

    @pytest.mark.asyncio
    async def test_send_turn_no_listener_with_delta(self) -> None:
        """StreamEvent with delta_text but no listener, and a mid-turn drain."""
        gw = _make_gateway()
        gw._client = InMemorySdkClient(
            [_stream({"type": "content_block_delta", "delta": {"text": "hi"}}), _result()],
            while_streaming=lambda: gw._approval._events.append(dict(_PENDING)),
        )

        await gw.send_turn("hello")

        assert gw._delta_seq == 1

    @pytest.mark.asyncio
    async def test_send_turn_stream_event_no_delta_text(self) -> None:
        """StreamEvent without delta_text falls through to outer dispatch."""
        events: list[dict[str, object]] = []
        gw, _ = _wired(_stream({"type": "message_start"}), _result(), on_event=events.append)

        await gw.send_turn("hello")

        assert [e for e in events if e.get("type") == "StreamEvent"]


class TestClaudeCapacityProbe:
    def test_init(self) -> None:
        probe = ClaudeCapacityProbe(cwd="/tmp/test")
        assert probe._cwd == "/tmp/test"
        assert probe._model is None

    def test_set_model(self) -> None:
        probe = ClaudeCapacityProbe(cwd="/tmp/test")
        probe.set_model("claude-sonnet")
        assert probe._model == "claude-sonnet"

    @pytest.mark.asyncio
    async def test_probe_connects_queries_disconnects(self) -> None:
        client = InMemorySdkClient([_result(session_id="probe-sess")])
        probe = ClaudeCapacityProbe(
            cwd="/tmp/test",
            model="claude-sonnet",
            client_factory=InMemorySdkClientFactory(client),
        )

        await probe.probe()

        assert (client.connects, len(client.queries), client.disconnects) == (1, 1, 1)


class TestBackendRuntime:
    """A backend profile reaches every SDK call the gateway and probe make."""

    @staticmethod
    def _local_runtime():
        from vibey.domain.claudeloop.services.backend_profile import BackendProfile

        return BackendProfile(
            name="local",
            base_url="http://127.0.0.1:11434",
            model_low="qwen2.5-coder:14b",
            model_medium="qwen2.5-coder:14b",
            model_high="qwen2.5-coder:32b",
            cli_path="/opt/claude",
        ).runtime(auth_token="ollama")

    def test_default_gateway_options_are_plain_anthropic(self) -> None:
        options = _make_gateway(max_budget_usd=5.0, effort="high")._options()
        assert options.env == {"CLAUDE_CODE_MAX_RETRIES": "10"}
        assert options.max_budget_usd == 5.0
        assert options.effort == "high"
        assert options.cli_path is None

    def test_local_gateway_options_carry_the_overlay_and_drop_phantom_budgets(self) -> None:
        gw = _make_gateway(
            max_budget_usd=5.0,
            effort="high",
            model="qwen2.5-coder:14b",
            backend=self._local_runtime(),
        )
        options = gw._options()
        assert options.env["ANTHROPIC_BASE_URL"] == "http://127.0.0.1:11434"
        assert options.env["ANTHROPIC_API_KEY"] == ""
        assert options.env["CLAUDE_CODE_MAX_RETRIES"] == "10"
        # Claude Code would enforce this against its guess about a free model.
        assert options.max_budget_usd is None
        # pass_effort defaults off for a local profile.
        assert options.effort is None
        assert options.cli_path == "/opt/claude"
        assert options.model == "qwen2.5-coder:14b"

    _LOCAL_RESULT = {
        "session_id": "sess-local",
        "total_cost_usd": 0.0008365,
        "usage": {"input_tokens": 157, "output_tokens": 2},
        "result": "OK",
    }

    @pytest.mark.asyncio
    async def test_local_send_turn_records_zero_cost_and_keeps_tokens(self) -> None:
        gw, _ = _wired(_result(**self._LOCAL_RESULT), backend=self._local_runtime())

        outcome = await gw.send_turn("hi")

        assert outcome.cost_usd == 0.0
        assert (outcome.input_tokens, outcome.output_tokens) == (157, 2)
        assert outcome.signals.local_backend is True
        assert outcome.raw_events[0]["reported_cost_usd"] == 0.0008365

    @pytest.mark.asyncio
    async def test_local_probe_asks_the_same_backend(self) -> None:
        factory = InMemorySdkClientFactory(InMemorySdkClient([_result(**self._LOCAL_RESULT)]))
        probe = ClaudeCapacityProbe(
            cwd="/tmp/test",
            model="qwen2.5-coder:14b",
            backend=self._local_runtime(),
            client_factory=factory,
        )

        outcome = await probe.probe()

        options = factory.options[0]
        assert options.env["ANTHROPIC_BASE_URL"] == "http://127.0.0.1:11434"
        assert options.cli_path == "/opt/claude"
        assert outcome.cost_usd == 0.0
        assert outcome.signals.local_backend is True


class TestAttachmentsReachTheGateway:
    @pytest.mark.asyncio
    async def test_a_mid_run_attach_reaches_the_gateway(self, tmp_path) -> None:
        from pathlib import Path

        from vibey.infrastructure.claudeloop.repositories.run_resource_store import RunResourceStore
        from vibey.infrastructure.claudeloop.services.resource_port_adapter import (
            ResourcePortAdapter,
        )

        store = RunResourceStore(tmp_path / "run" / "resources")
        adapter = ResourcePortAdapter(store)
        gw = _make_gateway(**adapter.gateway_payload())
        assert Path(store.attachments_dir) not in gw._options().add_dirs
        source = tmp_path / "notes.md"
        source.write_text("notes", encoding="utf-8")
        adapter.apply_mutate(action="add", kind="attachment", value=str(source))
        await gw.set_session_resources(**adapter.gateway_payload())
        assert Path(store.attachments_dir) in gw._options().add_dirs
        assert ResourcePortAdapter.ATTACHMENTS_HEADING in gw._system_prompt_append
