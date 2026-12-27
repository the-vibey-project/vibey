# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Final


class OllamaPull:
    """Pulling the local model into Ollama, for `vibey install --model`.

    Through the Ollama at `VIBEY_OLLAMA_URL` (the one endpoint setting), never the `ollama` command:
    the same HTTP API every other part of vibey talks to, so it works for an Ollama on another host
    as well as for this one. It waits a bounded time for Ollama to answer (a service that was just
    started may not listen yet), asks `OllamaModels` -- `vibey models`' own client -- whether the
    model is already there, and pulls nothing when it is. Otherwise it says the model and its
    download size first, then streams `POST /api/pull` through `PullProgress`, so the progress
    reads the same in a terminal and under `curl | sh`.

    Every refusal names the next step: install Ollama, start it, or run the command again (a pull
    that stopped resumes where it was, since Ollama keeps the layers it finished).

    Declared by `interfaces/ollama_pull_interface.py` (ADR-0016).
    """

    OLLAMA_URL_ENV: Final = "VIBEY_OLLAMA_URL"

    OLLAMA_DOWNLOAD_PAGE: Final = "https://ollama.com/download"

    RETRY_COMMAND: Final = "vibey install --model"

    DEFAULT_WAIT_SECONDS: Final = 30.0

    DEFAULT_READ_TIMEOUT_SECONDS: Final = 300.0

    _PROBE_TIMEOUT_SECONDS: Final = 5.0

    _POLL_SECONDS: Final = 1.0

    _HTTP_SCHEMES: Final = ("http", "https")

    _LATEST: Final = ":latest"
