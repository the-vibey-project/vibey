# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for infrastructure/api/binder.py — Click command tree builder."""

from __future__ import annotations

import click
import pytest
from click.testing import CliRunner

from tests.fakes.claudeloop_api import RecordingApiGateway
from vibey.infrastructure.claudeloop.controllers.binder import Binder
from vibey.infrastructure.claudeloop.controllers.discovered_method import DiscoveredMethod


def _method(path: str) -> DiscoveredMethod:
    return DiscoveredMethod.method_by_path(DiscoveredMethod.discover_surface())[path]


class TestEnsureGroup:
    def test_creates_new_group(self) -> None:
        parent = click.Group("root")
        child = Binder._ensure_group(parent, "child")
        assert isinstance(child, click.Group)
        assert parent.commands["child"] is child

    def test_reuses_existing_group(self) -> None:
        parent = click.Group("root")
        first = Binder._ensure_group(parent, "child")
        second = Binder._ensure_group(parent, "child")
        assert first is second

    def test_replaces_non_group_command(self) -> None:
        parent = click.Group("root")
        parent.add_command(click.Command("child", callback=lambda: None), "child")
        group = Binder._ensure_group(parent, "child")
        assert isinstance(group, click.Group)


class TestMakeClickCommand:
    def test_creates_command_with_params(self) -> None:
        cmd = Binder._make_click_command(_method("messages.create"), RecordingApiGateway())

        assert isinstance(cmd, click.Command)
        assert cmd.name == "create"
        param_names = [p.name for p in cmd.params]
        assert "json" in param_names
        assert "json_file" in param_names
        assert "raw" in param_names
        assert "stream" in param_names
        assert "max_items" in param_names


class TestBuildApiClickGroup:
    def test_builds_group_with_commands(self) -> None:
        gateway = RecordingApiGateway()
        group = Binder.build_api_click_group(gateway=gateway)
        assert isinstance(group, click.Group)

    def test_help_output(self) -> None:
        gateway = RecordingApiGateway()
        group = Binder.build_api_click_group(gateway=gateway)
        runner = CliRunner()
        result = runner.invoke(group, ["--help"])
        assert result.exit_code == 0
        assert "api" in result.output.lower() or "SDK" in result.output

    def test_unknown_provider_raises(self) -> None:
        gateway = RecordingApiGateway()
        group = Binder.build_api_click_group(gateway=gateway)
        runner = CliRunner()
        result = runner.invoke(group, ["--provider", "nonexistent", "messages"])
        assert result.exit_code != 0
        assert "unknown provider" in result.output


class TestCallbackDirect:
    """Exercise the callback's root-walk when there is no parent context."""

    def test_missing_root_obj_defaults_to_first_party(self) -> None:
        gateway = RecordingApiGateway("direct-ok")
        cmd = Binder._make_click_command(_method("messages.create"), gateway)

        result = CliRunner().invoke(cmd, [])

        assert result.exit_code == 0
        assert "direct-ok" in result.output
        assert gateway.printed[0][1]["provider"] == "first-party"


class TestCallbackViaFullGroup:
    """Exercise the callback through the real generated command tree."""

    def test_success_prints_result_with_default_provider(self) -> None:
        gateway = RecordingApiGateway("hello output")
        group = Binder.build_api_click_group(gateway=gateway)

        result = CliRunner().invoke(group, ["messages", "create", "--json", "{}"])

        assert result.exit_code == 0
        assert "hello output" in result.output
        path, options = gateway.printed[0]
        assert path == "messages.create"
        assert options["provider"] == "first-party"
        assert options["json_body"] == "{}"
        assert options["raw"] is False
        assert options["stream"] is False
        assert options["max_items"] is None

    def test_provider_propagates_through_nested_groups(self) -> None:
        gateway = RecordingApiGateway()
        group = Binder.build_api_click_group(gateway=gateway)

        # beta.agents.create is nested two levels deep, exercising the
        # multi-hop ctx.parent walk up to the root context.
        result = CliRunner().invoke(group, ["--provider", "aws", "beta", "agents", "create"])

        assert result.exit_code == 0
        assert gateway.printed[0][1]["provider"] == "aws"

    @pytest.mark.parametrize(
        "failure", [ValueError("bad value"), TypeError("bad type"), OSError("disk full")]
    )
    def test_an_error_from_the_gateway_becomes_a_click_exception(self, failure: Exception) -> None:
        group = Binder.build_api_click_group(gateway=RecordingApiGateway(failure=failure))

        result = CliRunner().invoke(group, ["messages", "create"])

        assert result.exit_code != 0
        assert str(failure) in result.output
