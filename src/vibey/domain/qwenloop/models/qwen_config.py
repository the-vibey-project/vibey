# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.qwenloop.models.backend import Backend
from vibey.domain.qwenloop.models.mcp_limits import McpLimits
from vibey.domain.qwenloop.models.tool_limits import ToolLimits
from vibey.domain.qwenloop.models.tool_protocol import ToolProtocol
from vibey.domain.qwenloop.services.config_support import ConfigSupport


@dataclass(frozen=True, slots=True)
class QwenConfig:
    backend: Backend = Backend.AUTO
    portable_profile: str = "qwen2.5-coder-14b-q5-k-m"
    nvidia_profile: str = "qwen2.5-coder-14b-bf16"
    idle_timeout_seconds: int = 900
    startup_timeout_seconds: int = 180
    context_window: int = 32_768
    max_turns: int = 40
    max_empty_reply_retries: int = ConfigSupport.DEFAULT_MAX_EMPTY_REPLY_RETRIES
    tool_protocol: ToolProtocol = ToolProtocol.AUTO
    max_recorded_argument_chars: int = ConfigSupport.DEFAULT_MAX_RECORDED_ARGUMENT_CHARS
    empty_reply_reasoning_excerpt_chars: int = (
        ConfigSupport.DEFAULT_EMPTY_REPLY_REASONING_EXCERPT_CHARS
    )
    max_tool_result_chars: int = ConfigSupport.DEFAULT_MAX_TOOL_RESULT_CHARS
    # The OpenAI-compatible base URL to attach to, `/v1` included. Empty means none is
    # configured, and `auto` selection then never picks the openai-compat backend.
    base_url: str = ""
    # The model name sent to an openai-compat endpoint. Managed servers ignore it.
    model: str = ConfigSupport.DEFAULT_ENDPOINT_MODEL
    # How long doctor, health, and start wait for an endpoint's model list.
    endpoint_timeout_seconds: int = 5
    # Whether an unconfigured sovereign model is chosen by this machine's memory (#383). Off, the
    # model is this era's default (sub-doctrine 8.d) on every machine.
    model_by_memory: bool = True
    # Derived, never read from a file or the environment: whether `model` was set by the config
    # file, the environment or --model, and why the model is the one it is.
    model_configured: bool = False
    model_reason: str = ""
    # How long the shell tool lets one command run before killing it (ADR-0045 §11).
    shell_timeout_seconds: int = 120
    # A tracked file shorter than this at HEAD is never judged gutted by a storm attempt.
    storm_gutted_min_lines: int = 40
    # A file is gutted when its net lost lines exceed this fraction of its HEAD length.
    storm_gutted_loss_fraction: float = 0.5
    turn_dispatch_mode: str = "auto"
    hybrid_concurrency: int = 2
    turn_queue_url: str = ""
    turn_queue_name: str = "vibey.llm.turns"
    # What one tool call may read or return: the config file's `[tools]` table.
    tools: ToolLimits = ToolLimits()
    # How the MCP client treats the servers a run reaches: the config file's `[mcp]` table.
    mcp: McpLimits = McpLimits()

    @property
    def endpoint_configured(self) -> bool:
        """Whether an operator named an endpoint, rather than qwenloop assuming one."""
        return bool(self.base_url)

    @property
    def endpoint_url(self) -> str:
        """The base URL openai-compat attaches to: the configured one, else Ollama's default."""
        return self.base_url or ConfigSupport.DEFAULT_ENDPOINT_BASE_URL
