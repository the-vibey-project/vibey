# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RunnerIdentity:
    """Which engine this process runs as (ADR-0064).

    One runner package carries two engines that differ only in the model they ask for:
    `gptossloop`, the sovereign default on GPT-OSS, and `qwenloop`, on a Qwen model. Each
    reads its own settings -- its own config file and its own environment variables -- so
    naming a model for one never changes the model the other runs.
    """

    #: The command and the engine id vibey knows it by.
    name: str
    #: The prefix of every environment variable it reads: `<PREFIX>_CONFIG`, and so on.
    env_prefix: str
    #: The model an OpenAI-compatible endpoint is asked for when nothing names one.
    default_model: str

    @property
    def env_config(self) -> str:
        """Names a config file. Unset: `<user config dir>/<name>/config.toml`."""
        return f"{self.env_prefix}_CONFIG"

    @property
    def env_base_url(self) -> str:
        """The OpenAI-compatible base URL to attach to (`base_url`), `/v1` included."""
        return f"{self.env_prefix}_BASE_URL"

    @property
    def env_model(self) -> str:
        """The model name the endpoint serves (`model`)."""
        return f"{self.env_prefix}_MODEL"

    @property
    def env_model_by_memory(self) -> str:
        """Whether an unconfigured model is chosen by memory (`model_by_memory`)."""
        return f"{self.env_prefix}_MODEL_BY_MEMORY"

    @property
    def env_shell_timeout(self) -> str:
        """How long the shell tool lets one command run (`shell_timeout_seconds`); 120 when
        unset."""
        return f"{self.env_prefix}_SHELL_TIMEOUT_SECONDS"

    @property
    def env_api_key(self) -> str:
        """The endpoint's API key: environment only, never a file or a flag."""
        return f"{self.env_prefix}_API_KEY"
