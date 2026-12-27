# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which loop services `vibey acp` keeps running: the user's configuration and the units'
environment file, never the editor's (ADR-0101, vibey#1029)."""

from pathlib import Path

from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport


def _config(tmp_path: Path, env: str) -> Path:
    env_file = tmp_path / "supervisor.env"
    env_file.write_text(env)
    config = tmp_path / "vibey.toml"
    config.write_text(f'[project]\nname = "p"\n[supervisor]\nenv_file = "{env_file}"\n')
    return config


def test_service_mode_in_the_env_file_names_the_loops(tmp_path: Path) -> None:
    config = _config(tmp_path, "VIBEY_ENGINE_INVOCATION=service\n")

    assert BootstrapSupport.acp_loop_services(config) == ("paidloop",)


def test_the_default_install_names_none(tmp_path: Path) -> None:
    assert BootstrapSupport.acp_loop_services(_config(tmp_path, "")) == ()


def test_a_setting_nobody_can_read_names_none(tmp_path: Path) -> None:
    config = _config(tmp_path, "VIBEY_ENGINE_INVOCATION=sideways\n")

    assert BootstrapSupport.acp_loop_services(config) == ()
