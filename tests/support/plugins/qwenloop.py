# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from pathlib import Path

import pytest

from tests.infrastructure.qwenloop.fakes import FakeOllamaModelProbe, FakeOllamaProbe


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Keep the operator's own gptossloop and qwenloop settings out of every test.

    The CLI layers `$QWENLOOP_CONFIG` (else the user config dir) and `QWENLOOP_*`
    variables into every command -- `GPTOSSLOOP_*` when it runs as gptossloop -- so a developer with Ollama configured would otherwise
    see the suite attach to it. Each test starts from an empty config file and no
    endpoint variables; the ones that want settings write or set their own.
    """
    config = tmp_path / "qwenloop-config.toml"
    config.write_text("", encoding="utf-8")
    monkeypatch.setenv("QWENLOOP_CONFIG", str(config))
    # The machine's own memory never picks a test's model (#383); a test that wants it says so.
    monkeypatch.setenv("GPTOSSLOOP_MODEL_BY_MEMORY", "0")
    for prefix in ("QWENLOOP", "GPTOSSLOOP"):
        for suffix in ("BASE_URL", "MODEL", "API_KEY", "SHELL_TIMEOUT_SECONDS"):
            monkeypatch.delenv(f"{prefix}_{suffix}", raising=False)
    monkeypatch.delenv("GPTOSSLOOP_CONFIG", raising=False)
    return config


@pytest.fixture
def no_local_ollama() -> FakeOllamaProbe:
    """A local-Ollama probe that answers "not running" unless a test says otherwise (#388),
    for a test to hand to the command line's composition."""
    return FakeOllamaProbe(available=False)


@pytest.fixture
def unknown_model_capabilities() -> FakeOllamaModelProbe:
    """What an Ollama says a model can do: unknown unless a test says."""
    return FakeOllamaModelProbe()
