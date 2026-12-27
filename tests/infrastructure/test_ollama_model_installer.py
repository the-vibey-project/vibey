# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`OllamaModelInstaller`: the local model as one dependency of the stack (#681)."""

from __future__ import annotations

from tests.fakes.recording_opener import RecordingOpener
from vibey.application.engine.services.interfaces.dependency_installer_interface import (
    DependencyInstallerInterface,
)
from vibey.domain.engine.models.dependency_state import DependencyState
from vibey.infrastructure.engine.models.model_install_result import ModelInstallResult
from vibey.infrastructure.engine.services.interfaces.ollama_model_installer_interface import (
    OllamaModelInstallerInterface,
)
from vibey.infrastructure.engine.services.ollama_model_installer import OllamaModelInstaller
from vibey.infrastructure.engine.services.ollama_models import OllamaModels

_URL = "http://ollama.test:11434"


class _Puller:
    def __init__(self, result: ModelInstallResult) -> None:
        self.result = result
        self.pulled: list[str] = []

    def install(self, tag, say, size):  # type: ignore[no-untyped-def]
        self.pulled.append(tag)
        say("pulling")
        return self.result


def _installer(
    *replies: object,
    model: str = "gpt-oss:20b",
    result: ModelInstallResult | None = None,
    said: list[str] | None = None,
) -> tuple[OllamaModelInstaller, _Puller]:
    opener = RecordingOpener(*replies)  # type: ignore[arg-type]
    puller = _Puller(result or ModelInstallResult(True, True, "pulled"))
    said = [] if said is None else said
    installer = OllamaModelInstaller(
        "model", model, OllamaModels(_URL, opener=opener), puller, say=said.append
    )
    return installer, puller


def _tags(*names: str) -> list[object]:
    return [{"models": [{"name": n} for n in names]}, *({} for _ in names)]


def test_check_is_ready_when_the_model_is_pulled() -> None:
    installer, puller = _installer(*_tags("gpt-oss:20b"))
    report = installer.check()
    assert (report.key, report.state, report.fix) == ("model", DependencyState.READY, "")
    assert puller.pulled == []


def test_an_untagged_model_matches_its_latest_tag() -> None:
    installer, _ = _installer(*_tags("llama:latest"), model="llama")
    assert installer.check().state == DependencyState.READY


def test_a_tagged_model_is_matched_as_written() -> None:
    installer, _ = _installer(*_tags("llama:latest:latest"), model="llama:latest")
    assert installer.check().state == DependencyState.MISSING


def test_check_reports_a_model_that_is_missing() -> None:
    installer, _ = _installer(*_tags("other:1"))
    report = installer.check()
    assert report.state == DependencyState.MISSING
    assert report.detail == "gpt-oss:20b is not pulled"
    assert report.fix == "vibey install --only model"


def test_check_reports_an_ollama_that_does_not_answer() -> None:
    installer, _ = _installer(b"not json")
    report = installer.check()
    assert report.state == DependencyState.STOPPED
    assert "no Ollama answered at" in report.detail


def test_install_pulls_through_the_puller_and_reports_the_change() -> None:
    said: list[str] = []
    installer, puller = _installer(said=said)
    report = installer.install()
    assert (report.state, report.changed, report.detail) == (DependencyState.READY, True, "pulled")
    assert puller.pulled == ["gpt-oss:20b"]
    assert said == ["pulling"]


def test_install_reports_a_failed_pull_with_the_fix() -> None:
    installer, _ = _installer(result=ModelInstallResult(False, False, "disk full"))
    report = installer.install()
    assert (report.state, report.detail) == (DependencyState.FAILED, "disk full")
    assert report.fix == "vibey install --only model"


def test_the_installer_satisfies_the_port() -> None:
    installer, _ = _installer()
    assert isinstance(installer, DependencyInstallerInterface)
    assert isinstance(installer, OllamaModelInstallerInterface)
