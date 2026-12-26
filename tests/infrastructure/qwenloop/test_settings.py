# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from pathlib import Path

import pytest

from vibey.domain.qwenloop.models.backend import Backend
from vibey.domain.qwenloop.models.mcp_limits import McpLimits
from vibey.domain.qwenloop.models.qwen_config import QwenConfig
from vibey.domain.qwenloop.services.config_support import ConfigSupport
from vibey.infrastructure.qwenloop.services.interfaces.settings_loader_interface import (
    SettingsLoaderInterface,
)
from vibey.infrastructure.qwenloop.services.settings_loader import SettingsLoader


def test_missing_default_file_is_an_empty_layer(tmp_path: Path) -> None:
    loader = SettingsLoader({}, default_path=tmp_path / "absent.toml")
    assert isinstance(loader, SettingsLoaderInterface)
    assert loader.path == tmp_path / "absent.toml"
    assert loader.load() == QwenConfig(model="qwen3:14b")
    assert loader.api_key == ""


def test_default_path_is_the_user_config_dir() -> None:
    assert SettingsLoader({}).path.name == "config.toml"
    assert SettingsLoader({}).path.parent.name == "qwenloop"


def test_file_then_environment_then_flags(tmp_path: Path) -> None:
    config = tmp_path / "config.toml"
    config.write_text(
        'base_url = "http://file:1/v1"\nmodel = "file-model"\nmax_turns = 12\n', encoding="utf-8"
    )
    environ = {"QWENLOOP_CONFIG": str(config)}
    from_file = SettingsLoader(environ).load()
    assert (from_file.base_url, from_file.model, from_file.max_turns) == (
        "http://file:1/v1",
        "file-model",
        12,
    )

    environ |= {"QWENLOOP_BASE_URL": "http://env:2/v1", "QWENLOOP_MODEL": "env-model"}
    from_env = SettingsLoader(environ).load({"base_url": None, "model": None})
    assert (from_env.base_url, from_env.model) == ("http://env:2/v1", "env-model")

    from_flags = SettingsLoader(environ).load(
        {"base_url": "http://flag:3/v1", "model": "flag-model", "backend": Backend.OPENAI_COMPAT}
    )
    assert (from_flags.base_url, from_flags.model, from_flags.backend) == (
        "http://flag:3/v1",
        "flag-model",
        Backend.OPENAI_COMPAT,
    )


def test_blank_environment_values_do_not_override(tmp_path: Path) -> None:
    config = tmp_path / "config.toml"
    config.write_text('model = "file-model"\n', encoding="utf-8")
    loaded = SettingsLoader(
        {"QWENLOOP_CONFIG": str(config), "QWENLOOP_MODEL": "  ", "QWENLOOP_BASE_URL": ""}
    ).load()
    assert loaded.model == "file-model"
    assert not loaded.endpoint_configured


def test_api_key_comes_from_the_environment_only() -> None:
    assert SettingsLoader({"QWENLOOP_API_KEY": " sk-local \n"}).api_key == "sk-local"


def test_a_named_config_file_that_is_missing_is_an_error(tmp_path: Path) -> None:
    missing = tmp_path / "nope.toml"
    with pytest.raises(ValueError, match="QWENLOOP_CONFIG names .*nope.toml, which does not exist"):
        SettingsLoader({"QWENLOOP_CONFIG": str(missing)}).load()


def test_malformed_toml_is_an_error_naming_the_file(tmp_path: Path) -> None:
    bad = tmp_path / "bad.toml"
    bad.write_text("base_url = \n", encoding="utf-8")
    with pytest.raises(ValueError, match="bad.toml is not valid TOML"):
        SettingsLoader({"QWENLOOP_CONFIG": str(bad)}).load()


def test_config_path_expands_the_home_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / "qwen.toml").write_text('model = "home-model"\n', encoding="utf-8")
    loader = SettingsLoader({"QWENLOOP_CONFIG": "~/qwen.toml"})
    assert loader.path == tmp_path / "qwen.toml"
    assert loader.load().model == "home-model"


def test_mcp_limits_are_read_from_the_mcp_table_and_a_bad_value_names_its_key(
    tmp_path: Path,
) -> None:
    """SP-LOOPS Phase 5, R5, R6, R13: the MCP client's bounds are declared configuration, each
    overridable from `[mcp]` (sub-doctrine 12.c), and a value nobody meant is refused by name."""
    default = SettingsLoader({}, default_path=tmp_path / "absent.toml").load().mcp
    assert default == McpLimits()
    assert isinstance(default, McpLimits)
    assert (
        default.request_timeout_seconds,
        default.restarts,
        default.close_grace_seconds,
        default.remote_calls_per_session,
        default.max_tools,
    ) == (60.0, 1, 2.0, 64, 1024)
    config = tmp_path / "config.toml"
    config.write_text(
        "[mcp]\nrequest_timeout_seconds = 5\nrestarts = 0\nclose_grace_seconds = 0\n"
        "remote_calls_per_session = 3\nmax_tools = 10\n",
        encoding="utf-8",
    )
    loaded = SettingsLoader({"QWENLOOP_CONFIG": str(config)}).load().mcp
    assert loaded == McpLimits(
        request_timeout_seconds=5.0,
        restarts=0,
        close_grace_seconds=0.0,
        remote_calls_per_session=3,
        max_tools=10,
    )
    refused = {
        "mcp = 3": "mcp must be a table of MCP limits",
        "[mcp]\nretries = 2": "unknown qwenloop mcp key\\(s\\): retries",
        "[mcp]\nrequest_timeout_seconds = 0": "mcp.request_timeout_seconds must be a positive, "
        "finite number of seconds",
        "[mcp]\nrequest_timeout_seconds = inf": "mcp.request_timeout_seconds must be",
        "[mcp]\nrequest_timeout_seconds = true": "mcp.request_timeout_seconds must be",
        '[mcp]\nrequest_timeout_seconds = "5"': "mcp.request_timeout_seconds must be",
        "[mcp]\nclose_grace_seconds = -1": "mcp.close_grace_seconds must be a non-negative, "
        "finite number of seconds",
        "[mcp]\nrestarts = -1": "mcp.restarts must be a non-negative integer, got -1",
        "[mcp]\nrestarts = true": "mcp.restarts must be a non-negative integer, got True",
        "[mcp]\nremote_calls_per_session = 1.5": "mcp.remote_calls_per_session must be a "
        "non-negative integer, got 1.5",
        "[mcp]\nmax_tools = 0": "mcp.max_tools must be a positive integer, got 0",
    }
    for body, message in refused.items():
        config.write_text(body + "\n", encoding="utf-8")
        with pytest.raises(ValueError, match=message):
            SettingsLoader({"QWENLOOP_CONFIG": str(config)}).load()


def test_each_engine_reads_only_its_own_settings(tmp_path: Path) -> None:
    """ADR-0064: gptossloop reads GPTOSSLOOP_* and asks for gpt-oss:20b; qwenloop reads
    QWENLOOP_* and asks for qwen3:14b. A model named for one never reaches the other."""
    from vibey.domain.qwenloop.services.config_support import ConfigSupport

    environ = {
        "GPTOSSLOOP_BASE_URL": "http://gpt:1/v1",
        "GPTOSSLOOP_API_KEY": "gpt-key",
        "QWENLOOP_MODEL": "qwen3:32b",
        "QWENLOOP_API_KEY": "qwen-key",
    }
    absent = tmp_path / "absent.toml"
    gptoss = SettingsLoader(environ, identity=ConfigSupport.gptossloop(), default_path=absent)
    qwen = SettingsLoader(environ, identity=ConfigSupport.qwenloop(), default_path=absent)
    assert (gptoss.load().model, gptoss.load().base_url, gptoss.api_key) == (
        ConfigSupport.DEFAULT_ENDPOINT_MODEL,
        "http://gpt:1/v1",
        "gpt-key",
    )
    assert (qwen.load().model, qwen.load().base_url, qwen.api_key) == ("qwen3:32b", "", "qwen-key")
    assert SettingsLoader({}, identity=ConfigSupport.gptossloop()).path.parent.name == "gptossloop"
    with pytest.raises(ValueError, match="GPTOSSLOOP_CONFIG names"):
        SettingsLoader(
            {"GPTOSSLOOP_CONFIG": str(absent)}, identity=ConfigSupport.gptossloop()
        ).load()


def test_shell_timeout_from_file_and_environment(tmp_path: Path) -> None:
    config = tmp_path / "config.toml"
    config.write_text("shell_timeout_seconds = 300\n", encoding="utf-8")
    environ = {"QWENLOOP_CONFIG": str(config)}
    assert SettingsLoader(environ).load().shell_timeout_seconds == 300

    blank = environ | {"QWENLOOP_SHELL_TIMEOUT_SECONDS": "  "}
    assert SettingsLoader(blank).load().shell_timeout_seconds == 300

    environ |= {"QWENLOOP_SHELL_TIMEOUT_SECONDS": "600"}
    assert SettingsLoader(environ).load().shell_timeout_seconds == 600
    flagged = SettingsLoader(environ).load({"shell_timeout_seconds": 900})
    assert flagged.shell_timeout_seconds == 900

    with pytest.raises(ValueError, match="positive"):
        SettingsLoader({"QWENLOOP_SHELL_TIMEOUT_SECONDS": "0"}, default_path=tmp_path / "x").load()


def test_each_engine_reads_its_own_shell_timeout(tmp_path: Path) -> None:
    environ = {"GPTOSSLOOP_SHELL_TIMEOUT_SECONDS": "700"}
    absent = tmp_path / "absent.toml"
    gptoss = SettingsLoader(environ, identity=ConfigSupport.gptossloop(), default_path=absent)
    assert gptoss.load().shell_timeout_seconds == 700
    assert SettingsLoader(environ, default_path=absent).load().shell_timeout_seconds == 120
