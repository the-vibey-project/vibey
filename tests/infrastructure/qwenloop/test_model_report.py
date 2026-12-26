# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`model verify <entry>` and `doctor` say which model, on which backend, in what state (#898)."""

from __future__ import annotations

import hashlib
import json
import threading
from collections.abc import Iterator
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from typer.testing import CliRunner

from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp
from vibey.domain.qwenloop.models.backend import Backend
from vibey.domain.qwenloop.models.backend_choice import BackendChoice
from vibey.domain.qwenloop.models.qwen_config import QwenConfig
from vibey.domain.qwenloop.services.model_catalogue import ModelCatalogue
from vibey.infrastructure.qwenloop.models.profiles import Profiles
from vibey.infrastructure.qwenloop.repositories.model_cache import ModelCache

_CONTENT = b"model bytes"
_PINNED = replace(
    Profiles.PORTABLE, size=len(_CONTENT), sha256=hashlib.sha256(_CONTENT).hexdigest()
)
_ENTRY = replace(ModelCatalogue().get("qwen2.5-coder-14b"), gguf=_PINNED, unverified=("vllm",))


def _install(root: Path, content: bytes = _CONTENT) -> Path:
    directory = ModelCache(root).profile_dir(_PINNED)
    directory.mkdir(parents=True)
    target = directory / str(_PINNED.filename)
    target.write_bytes(content)
    manifest = {
        "revision": _PINNED.revision,
        "installed_sha256": hashlib.sha256(content).hexdigest(),
    }
    (directory / "installed.json").write_text(json.dumps(manifest))
    return target


def test_a_file_that_matches_its_manifest_but_not_the_pin_is_refused(tmp_path: Path) -> None:
    _install(tmp_path, b"other bytes")

    with pytest.raises(ValueError, match="pinned catalogue digest"):
        ModelCache(tmp_path).verify(_PINNED)


def test_installed_says_where_without_hashing(tmp_path: Path) -> None:
    cache = ModelCache(tmp_path)
    assert cache.installed(_PINNED) is None
    assert cache.installed(Profiles.NVIDIA_BF16) is None
    target = _install(tmp_path, b"never hashed")

    assert cache.installed(_PINNED) == target


def _served(tag: str) -> str:
    return tag


def _missing(tag: str) -> str:
    raise RuntimeError("no such model")


def test_both_artifacts_of_an_entry_are_checked(tmp_path: Path) -> None:
    target = _install(tmp_path)

    lines, ok = QwenloopApp._verify_entry(
        _ENTRY, QwenConfig(), cache=ModelCache(tmp_path), served=_served
    )

    assert ok
    assert lines == [
        f"llama.cpp: {_PINNED.name} ok ({target})",
        f"ollama: qwen2.5-coder:14b served by {QwenConfig().endpoint_url}",
        "vllm: never load-tested for qwen2.5-coder-14b (unverified)",
    ]


def test_a_missing_artifact_fails_and_names_the_fix(tmp_path: Path) -> None:
    lines, ok = QwenloopApp._verify_entry(
        _ENTRY, QwenConfig(), cache=ModelCache(tmp_path), served=_missing
    )

    assert not ok
    assert lines[:4] == [
        f"llama.cpp: {_PINNED.name} not installed",
        "fix: qwenloop model install --profile portable",
        "ollama: qwen2.5-coder:14b not served: no such model",
        "fix: ollama pull qwen2.5-coder:14b",
    ]


def test_a_corrupt_artifact_and_another_profile_are_reported(tmp_path: Path) -> None:
    _install(tmp_path, b"other bytes")
    cache = ModelCache(tmp_path)

    lines, ok = QwenloopApp._verify_entry(_ENTRY, QwenConfig(), backend="llama.cpp", cache=cache)
    other = replace(_ENTRY, gguf=replace(_PINNED, name="other"))
    unbuilt, _ = QwenloopApp._verify_entry(other, QwenConfig(), backend="llama.cpp", cache=cache)

    assert not ok
    assert lines[0].startswith(f"llama.cpp: {_PINNED.name} FAILED: ")
    assert unbuilt[1] == "fix: none yet: qwenloop model install installs the portable profile only"


@pytest.mark.parametrize(("backend", "ok"), [("all", True), ("llama.cpp", False)])
def test_an_entry_without_a_gguf_fails_only_when_llama_cpp_was_asked(
    backend: str, ok: bool, tmp_path: Path
) -> None:
    lines, passed = QwenloopApp._verify_entry(
        replace(_ENTRY, gguf=None), QwenConfig(), backend=backend, served=_served
    )

    assert passed is ok
    assert lines[0] == "llama.cpp: qwen2.5-coder-14b pins no GGUF"


@pytest.mark.parametrize(("backend", "ok"), [("all", True), ("ollama", False)])
def test_an_entry_without_a_tag_fails_only_when_ollama_was_asked(
    backend: str, ok: bool, tmp_path: Path
) -> None:
    _install(tmp_path)

    lines, passed = QwenloopApp._verify_entry(
        replace(_ENTRY, ollama=None),
        QwenConfig(),
        backend=backend,
        cache=ModelCache(tmp_path),
    )

    assert passed is ok
    assert "ollama: qwen2.5-coder-14b pins no Ollama tag" in lines


def test_doctor_names_the_managed_model_and_how_to_install_it(tmp_path: Path) -> None:
    llama = BackendChoice(Backend.LLAMA_CPP, "asked for")
    cache = ModelCache(tmp_path)

    absent = QwenloopApp._doctor_model_lines(llama, cache=cache)
    directory = cache.profile_dir(Profiles.PORTABLE)
    directory.mkdir(parents=True)
    (directory / str(Profiles.PORTABLE.filename)).write_bytes(b"x")
    (directory / "installed.json").write_text("{}")
    present = QwenloopApp._doctor_model_lines(llama, cache=cache)
    vllm = QwenloopApp._doctor_model_lines(BackendChoice(Backend.VLLM, "a GPU"), cache=cache)

    assert absent == [
        "backend: llama.cpp (asked for)",
        f"selected: {Profiles.PORTABLE.name} (the managed llama.cpp server loads its pinned profile)",
        "installed: no",
        "fix: qwenloop model install --profile portable",
    ]
    assert present[-1] == f"installed: {directory / str(Profiles.PORTABLE.filename)}"
    assert vllm[-1] == "installed: through vLLM's own Hugging Face cache (doctor does not check it)"


def test_the_command_exits_1_when_an_entry_does_not_verify(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    monkeypatch.setenv("QWENLOOP_BASE_URL", "http://127.0.0.1:1/v1")
    runner = CliRunner()

    result = runner.invoke(QwenloopApp.app, ["model", "verify", "qwen2.5-coder-14b"])
    bad_backend = runner.invoke(
        QwenloopApp.app, ["model", "verify", "qwen2.5-coder-14b", "--backend", "mlx"]
    )
    unknown = runner.invoke(QwenloopApp.app, ["model", "verify", "nothing"])

    assert result.exit_code == 1, result.output
    assert "not installed" in result.stdout
    assert "not served" in result.stdout
    assert [bad_backend.exit_code, unknown.exit_code] == [2, 2]


class _Models(BaseHTTPRequestHandler):
    """A loopback endpoint that serves one model list."""

    def do_GET(self) -> None:
        body = json.dumps({"data": [{"id": "qwen2.5-coder:14b"}]}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        pass


@pytest.fixture
def endpoint() -> Iterator[str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Models)
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}/v1"
    server.shutdown()
    thread.join()
    server.server_close()


def test_the_command_exits_0_when_what_was_asked_for_verifies(
    endpoint: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("QWENLOOP_BASE_URL", endpoint)

    result = CliRunner().invoke(
        QwenloopApp.app, ["model", "verify", "qwen2.5-coder-14b", "--backend", "ollama"]
    )

    assert result.exit_code == 0, result.output
    assert f"served by {endpoint}" in result.stdout


def test_without_an_entry_the_profile_is_verified_as_before(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))

    result = CliRunner().invoke(QwenloopApp.app, ["model", "verify"])

    assert result.exit_code == 2
    assert "not installed" in result.output
