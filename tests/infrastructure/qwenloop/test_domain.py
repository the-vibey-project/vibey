# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from pathlib import Path

import pytest

from vibey.application.qwenloop.services.backend_selector import BackendSelector
from vibey.application.qwenloop.services.interfaces.backend_selector_interface import (
    BackendSelectorInterface,
)
from vibey.domain.qwenloop.models.backend import Backend
from vibey.domain.qwenloop.models.backend_choice import BackendChoice
from vibey.domain.qwenloop.models.capacity_kind import CapacityKind
from vibey.domain.qwenloop.models.chat_chunk import ChatChunk
from vibey.domain.qwenloop.models.effort import Effort
from vibey.domain.qwenloop.models.hardware import Hardware
from vibey.domain.qwenloop.models.qwen_config import QwenConfig
from vibey.domain.qwenloop.models.run_status import RunStatus
from vibey.domain.qwenloop.models.server_info import ServerInfo
from vibey.domain.qwenloop.models.tool_limits import ToolLimits
from vibey.domain.qwenloop.services.config_support import ConfigSupport
from vibey.domain.qwenloop.services.interfaces.qwen_config_parser_interface import (
    QwenConfigParserInterface,
)
from vibey.domain.qwenloop.services.model_support import ModelSupport
from vibey.domain.qwenloop.services.qwen_config_parser import QwenConfigParser
from vibey.infrastructure.qwenloop.services.inference import Inference
from vibey.infrastructure.qwenloop.services.sandbox_tools import SandboxTools

parser = QwenConfigParser()
selector = BackendSelector()


HERETIC_V2_TAG = "hf.co/mradermacher/gpt-oss-20b-heretic-v2-GGUF:MXFP4_MOE"


def test_default_config() -> None:
    assert parser.parse({}) == QwenConfig()
    assert isinstance(parser, QwenConfigParserInterface)


@pytest.mark.asyncio
async def test_every_coding_tool_name_has_a_schema_and_a_dispatch(tmp_path: Path) -> None:
    # The three-way check: the catalogue, the schema the model is shown and the dispatcher
    # agree on every name, the two skill tools (SP-LOOPS Phase 5, R10) included.
    assert len(ModelSupport.CODING_TOOL_NAMES) == 14
    assert ModelSupport.CODING_TOOL_NAMES[
        ModelSupport.CODING_TOOL_NAMES.index("mcp_call") + 1 :
    ] == (
        "skills_list",
        "skill_read",
    )
    assert (
        tuple(tool["function"]["name"] for tool in Inference._CODING_TOOLS)
        == ModelSupport.CODING_TOOL_NAMES
    )  # type: ignore[index]
    (tmp_path / "a.txt").write_text("a\n")
    tools = SandboxTools(tmp_path)
    assert tools.tool_names == ModelSupport.CODING_TOOL_NAMES
    for name in ModelSupport.CODING_TOOL_NAMES:
        result = await tools.execute(name, {"path": "a.txt"})
        assert "unknown tool" not in str(result.get("error", "")), name


def test_config_validation() -> None:
    with pytest.raises(ValueError):
        parser.parse({"max_turns": 0})
    with pytest.raises(ValueError):
        parser.parse({"idle_timeout_seconds": -1})
    with pytest.raises(ValueError):
        parser.parse({"backend": "unknown"})
    with pytest.raises(ValueError, match="positive"):
        parser.parse({"endpoint_timeout_seconds": 0})
    with pytest.raises(ValueError, match="turn_dispatch_mode"):
        parser.parse({"turn_dispatch_mode": "unknown"})
    with pytest.raises(ValueError, match="turn_queue_url"):
        parser.parse({"turn_dispatch_mode": "rabbitmq"})
    with pytest.raises(ValueError, match="turn_queue_name"):
        parser.parse({"turn_queue_name": "   "})


def test_rabbitmq_turn_dispatch_is_explicitly_configured() -> None:
    configured = parser.parse(
        {
            "turn_dispatch_mode": "rabbitmq",
            "turn_queue_url": "amqp://broker/vibey",
            "turn_queue_name": "custom.turns",
        }
    )
    assert (
        configured.turn_dispatch_mode,
        configured.turn_queue_url,
        configured.turn_queue_name,
    ) == ("rabbitmq", "amqp://broker/vibey", "custom.turns")


def test_hybrid_turn_dispatch_accepts_a_positive_concurrency() -> None:
    configured = parser.parse({"turn_dispatch_mode": "hybrid", "hybrid_concurrency": 4})
    assert configured.turn_dispatch_mode == "hybrid"
    assert configured.hybrid_concurrency == 4


def test_hybrid_turn_dispatch_rejects_non_positive_concurrency() -> None:
    with pytest.raises(ValueError, match="hybrid_concurrency"):
        parser.parse({"turn_dispatch_mode": "hybrid", "hybrid_concurrency": 0})


def test_tool_limits_default_and_come_from_the_tools_table() -> None:
    default = parser.parse({})
    assert isinstance(default, QwenConfig)
    assert default.tools == ToolLimits()
    assert default.tools.skip_dirs == ConfigSupport.DEFAULT_SKIP_DIRS
    assert ".git" in ConfigSupport.DEFAULT_SKIP_DIRS
    configured = parser.parse(
        {"tools": {"max_search_matches": 7, "max_read_chars": "50", "skip_dirs": ["vendor"]}}
    )
    assert configured.tools == ToolLimits(
        max_search_matches=7, max_read_chars=50, skip_dirs=("vendor",)
    )
    assert default.tools.search_timeout_seconds == 10.0
    timed = parser.parse({"tools": {"search_timeout_seconds": 2, "max_skipped_examples": 3}})
    assert (timed.tools.search_timeout_seconds, timed.tools.max_skipped_examples) == (2.0, 3)


@pytest.mark.parametrize(
    ("tools", "message"),
    [
        ("100", "tools must be a table"),
        ({"max_matches": 5}, "unknown qwenloop tools key\\(s\\): max_matches"),
        ({"max_find_results": 0}, "tools.max_find_results must be positive"),
        ({"max_line_chars": -1}, "tools.max_line_chars must be positive"),
        ({"skip_dirs": ".git"}, "tools.skip_dirs must be a list"),
        ({"skip_dirs": [".git", 3]}, "tools.skip_dirs must be a list"),
        ({"skip_dirs": [""]}, "tools.skip_dirs must be a list"),
        ({"max_skipped_examples": 0}, "tools.max_skipped_examples must be positive"),
        ({"search_timeout_seconds": 0}, "tools.search_timeout_seconds must be a positive"),
        ({"search_timeout_seconds": float("inf")}, "tools.search_timeout_seconds must be a"),
        ({"search_timeout_seconds": float("nan")}, "tools.search_timeout_seconds must be a"),
        ({"search_timeout_seconds": "soon"}, "tools.search_timeout_seconds must be a"),
    ],
)
def test_tool_limits_refuse_what_they_cannot_honour(tools: object, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        parser.parse({"tools": tools})


def test_config_refuses_unknown_keys_instead_of_ignoring_them() -> None:
    with pytest.raises(ValueError, match="unknown qwenloop config key\\(s\\): api_key, base-url"):
        parser.parse({"base-url": "http://x/v1", "api_key": "secret"})


def test_endpoint_is_unconfigured_by_default_and_falls_back_to_ollama() -> None:
    config = parser.parse({})
    assert not config.endpoint_configured
    assert (
        config.endpoint_url
        == ConfigSupport.DEFAULT_ENDPOINT_BASE_URL
        == "http://127.0.0.1:11434/v1"
    )
    assert config.model == ConfigSupport.DEFAULT_ENDPOINT_MODEL == HERETIC_V2_TAG


def test_endpoint_settings_are_parsed_and_normalised() -> None:
    config = parser.parse(
        {
            "backend": "openai-compat",
            "base_url": "  http://gpu-box:8000/v1/  ",
            "model": " qwen2.5-coder:1.5b ",
            "endpoint_timeout_seconds": 9,
        }
    )
    assert config.backend is Backend.OPENAI_COMPAT
    assert config.endpoint_configured
    assert config.base_url == config.endpoint_url == "http://gpu-box:8000/v1"
    assert config.model == "qwen2.5-coder:1.5b"
    assert config.endpoint_timeout_seconds == 9


@pytest.mark.parametrize(
    "url", ["file:///etc/passwd", "ftp://host/v1", "127.0.0.1:11434/v1", "http://"]
)
def test_base_url_must_be_http_with_a_host(url: str) -> None:
    with pytest.raises(ValueError, match="base_url must be an http:// or https:// URL"):
        parser.parse({"base_url": url})


@pytest.mark.parametrize("url", ["http://u@host/v1"])
def test_base_url_must_not_embed_credentials(url: str) -> None:
    with pytest.raises(ValueError, match="must not include credentials"):
        parser.parse({"base_url": url})


def test_model_must_not_be_blank() -> None:
    with pytest.raises(ValueError, match="model must name"):
        parser.parse({"model": "   "})


def test_backend_auto_requires_linux_large_gpu_and_vllm() -> None:
    assert isinstance(selector, BackendSelectorInterface)
    assert (
        selector.select(
            Backend.AUTO, Hardware("Darwin"), vllm_installed=True, endpoint_configured=False
        ).backend
        is Backend.LLAMA_CPP
    )
    selected = selector.select(
        Backend.AUTO,
        Hardware("Linux", 40 * 1024**3),
        vllm_installed=True,
        endpoint_configured=False,
    )
    assert selected.backend is Backend.VLLM
    assert "40 GiB" in selected.reason
    assert (
        selector.select(
            Backend.VLLM, Hardware("Darwin"), vllm_installed=False, endpoint_configured=False
        ).backend
        is Backend.VLLM
    )


def test_vllm_threshold_is_configurable() -> None:
    small = BackendSelector(vllm_min_vram_bytes=24 * 1024**3)
    selected = small.select(
        Backend.AUTO,
        Hardware("Linux", 24 * 1024**3),
        vllm_installed=True,
        endpoint_configured=False,
    )
    assert selected.backend is Backend.VLLM
    assert "24 GiB" in selected.reason


def test_configured_endpoint_outranks_hardware_but_not_an_explicit_request() -> None:
    attached = selector.select(
        Backend.AUTO, Hardware("Linux", 80 * 1024**3), vllm_installed=True, endpoint_configured=True
    )
    assert attached.backend is Backend.OPENAI_COMPAT
    assert "endpoint is configured" in attached.reason
    explicit = selector.select(
        Backend.LLAMA_CPP, Hardware("Darwin"), vllm_installed=False, endpoint_configured=True
    )
    assert explicit.backend is Backend.LLAMA_CPP
    requested = selector.select(
        Backend.OPENAI_COMPAT, Hardware("Darwin"), vllm_installed=False, endpoint_configured=False
    )
    assert requested.backend is Backend.OPENAI_COMPAT


def test_server_info_keeps_the_token_out_of_its_repr() -> None:
    info = ServerInfo(Backend.OPENAI_COMPAT, "m", "http://x/v1", False, True, token="sk-secret")
    assert "sk-secret" not in repr(info)
    assert info.model == ""


def test_capacity_outranks_completion() -> None:
    assert ModelSupport.terminal_status(CapacityKind.LOCAL_BUSY, True) is RunStatus.FAILED
    assert ModelSupport.terminal_status(CapacityKind.AVAILABLE, True) is RunStatus.COMPLETED
    assert ModelSupport.terminal_status(CapacityKind.AVAILABLE, False) is RunStatus.RUNNING


def test_a_running_local_ollama_is_the_default_backend_when_nothing_is_configured() -> None:
    linux_gpu = Hardware("Linux", nvidia_vram_bytes=80 * 1024**3)
    chosen = selector.select(
        Backend.AUTO,
        linux_gpu,
        vllm_installed=True,
        endpoint_configured=False,
        ollama_available=True,
    )
    assert chosen == BackendChoice(
        Backend.OPENAI_COMPAT, "a local Ollama is running: the default backend"
    )
    # an explicit backend and a configured endpoint still decide first
    assert (
        selector.select(
            Backend.LLAMA_CPP,
            linux_gpu,
            vllm_installed=True,
            endpoint_configured=False,
            ollama_available=True,
        ).reason
        == "explicit configuration"
    )
    assert (
        selector.select(
            Backend.AUTO,
            linux_gpu,
            vllm_installed=True,
            endpoint_configured=True,
            ollama_available=True,
        ).reason
        == "an OpenAI-compatible endpoint is configured"
    )
    # without a running Ollama nothing changes
    assert (
        selector.select(
            Backend.AUTO, linux_gpu, vllm_installed=True, endpoint_configured=False
        ).backend
        is Backend.VLLM
    )


def test_empty_reply_retries_are_declared_configuration() -> None:
    # declared, not compiled in: the default lives on QwenConfig and a file can change it
    assert (
        QwenConfig().max_empty_reply_retries == ConfigSupport.DEFAULT_MAX_EMPTY_REPLY_RETRIES == 2
    )
    assert parser.parse({"max_empty_reply_retries": 5}).max_empty_reply_retries == 5
    # zero is meaningful: the first empty reply fails the run, as it did before
    assert parser.parse({"max_empty_reply_retries": 0}).max_empty_reply_retries == 0
    with pytest.raises(ValueError, match="max_empty_reply_retries must be a non-negative integer"):
        parser.parse({"max_empty_reply_retries": -1})


def test_changed_value_objects_conform_to_their_declared_contracts() -> None:
    # ADR-0016: every class this change touched has its seam beside it, and meets it
    assert isinstance(QwenConfig(), QwenConfig)
    chunk = ChatChunk(finish_reason="stop", reasoning="thinking")
    assert isinstance(chunk, ChatChunk)
    assert (chunk.finish_reason, chunk.reasoning) == ("stop", "thinking")


def test_recording_caps_are_declared_configuration() -> None:
    config = QwenConfig()
    assert (
        config.max_recorded_argument_chars
        == ConfigSupport.DEFAULT_MAX_RECORDED_ARGUMENT_CHARS
        == 200
    )
    assert (
        config.empty_reply_reasoning_excerpt_chars
        == ConfigSupport.DEFAULT_EMPTY_REPLY_REASONING_EXCERPT_CHARS
        == 400
    )
    parsed = parser.parse(
        {"max_recorded_argument_chars": 0, "empty_reply_reasoning_excerpt_chars": 0}
    )
    # zero is meaningful for both: record no argument values, and no excerpt at all
    assert (parsed.max_recorded_argument_chars, parsed.empty_reply_reasoning_excerpt_chars) == (
        0,
        0,
    )


def test_the_tool_result_cap_is_declared_configuration_and_never_zero() -> None:
    assert parser.parse({}).max_tool_result_chars == 12_000
    assert parser.parse({"max_tool_result_chars": 64_000}).max_tool_result_chars == 64_000
    with pytest.raises(ValueError, match="max_tool_result_chars must be positive"):
        parser.parse({"max_tool_result_chars": 0})


@pytest.mark.parametrize(
    "key",
    [
        "max_empty_reply_retries",
        "max_recorded_argument_chars",
        "empty_reply_reasoning_excerpt_chars",
        "max_tool_result_chars",
    ],
)
@pytest.mark.parametrize("value", [-1, float("inf"), float("nan"), 1.5, True, "many"])
def test_recording_bounds_must_be_finite_non_negative_integers(key: str, value: object) -> None:
    # a TOML file can say `inf` or `nan`; a bound either of those is no bound at all
    with pytest.raises(ValueError, match=f"{key} must be a non-negative integer"):
        parser.parse({key: value})


def test_the_two_engines_differ_only_in_name_prefix_and_model() -> None:
    """ADR-0064: one runner, two engines; each derives its own variable names."""
    from vibey.domain.qwenloop.models.runner_identity import (
        RunnerIdentity,
    )
    from vibey.domain.qwenloop.services.config_support import ConfigSupport

    assert isinstance(ConfigSupport.gptossloop(), RunnerIdentity)
    assert (ConfigSupport.gptossloop().name, ConfigSupport.gptossloop().default_model) == (
        "gptossloop",
        HERETIC_V2_TAG,
    )
    assert (ConfigSupport.qwenloop().name, ConfigSupport.qwenloop().default_model) == (
        "qwenloop",
        "qwen3:14b",
    )
    assert (
        ConfigSupport.gptossloop().env_config,
        ConfigSupport.gptossloop().env_base_url,
        ConfigSupport.gptossloop().env_model,
        ConfigSupport.gptossloop().env_api_key,
    ) == ("GPTOSSLOOP_CONFIG", "GPTOSSLOOP_BASE_URL", "GPTOSSLOOP_MODEL", "GPTOSSLOOP_API_KEY")
    assert ConfigSupport.qwenloop().env_model == "QWENLOOP_MODEL"
    assert QwenConfigParser(default_model="qwen3:14b").parse({}).model == "qwen3:14b"


def test_extreme_is_finite_and_matches_ultra_budget() -> None:
    assert Effort.EXTREME.default_max_turns == Effort.ULTRA.default_max_turns
    assert Effort.EXTREME.default_max_turns > Effort.STANDARD.default_max_turns


def test_effort_parser_rejects_unknown_values() -> None:
    assert Effort.parse("EXTREME") is Effort.EXTREME
    with pytest.raises(ValueError, match="expected one of"):
        Effort.parse("eternal")


def test_shell_timeout_default_and_validation() -> None:
    assert QwenConfigParser().parse({}).shell_timeout_seconds == 120
    assert QwenConfigParser().parse({"shell_timeout_seconds": 600}).shell_timeout_seconds == 600
    for bad in (0, -1):
        with pytest.raises(ValueError, match="positive"):
            QwenConfigParser().parse({"shell_timeout_seconds": bad})
