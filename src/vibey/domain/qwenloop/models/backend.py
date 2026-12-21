# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class Backend(StrEnum):
    AUTO = "auto"
    LLAMA_CPP = "llama.cpp"
    VLLM = "vllm"
    # Attach to an OpenAI-compatible server someone else runs (Ollama is the primary
    # target) instead of spawning llama-server or vllm. See ADR 0003.
    OPENAI_COMPAT = "openai-compat"
