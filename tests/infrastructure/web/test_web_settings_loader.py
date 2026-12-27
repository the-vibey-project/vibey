# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`[web]` read from the person's own `vibey.toml`, narrowed by a project's and never widened
(ADR-0102, SP-ACP Task 9b).

Module-level test functions rather than a class with an interface beside it (ADR-0016)."""

from pathlib import Path

import pytest

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.web_tool_settings import WebToolSettings
from vibey.infrastructure.engine.services.interfaces.web_tool_settings_loader_interface import (
    WebToolSettingsLoaderInterface,
)
from vibey.infrastructure.engine.services.web_tool_settings_loader import WebToolSettingsLoader


def _file(folder: Path, name: str, text: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text(text, encoding="utf-8")
    return path


def test_the_loader_meets_its_seam() -> None:
    assert isinstance(WebToolSettingsLoader.web_settings(), WebToolSettingsLoaderInterface)


def test_no_file_and_no_table_are_the_defaults(tmp_path: Path) -> None:
    assert WebToolSettingsLoader.web_settings().load(tmp_path / "missing.toml") == WebToolSettings()
    plain = _file(tmp_path, "vibey.toml", "[hub]\nport = 8765\n")
    assert WebToolSettingsLoader.web_settings().load(plain) == WebToolSettings()


def test_every_key_is_read(tmp_path: Path) -> None:
    path = _file(
        tmp_path,
        "vibey.toml",
        """
[web]
searches_per_hour = 10
fetches_per_hour = 4
session_searches = 12
session_fetches = 3
allow_hosts = ["python.org", "docs.rs"]
deny_hosts = ["paste.example"]
max_bytes = 200000
max_chars = 5000
timeout_seconds = 7.5
max_redirects = 1
content_types = ["text/html", "text/plain"]
""",
    )
    assert WebToolSettingsLoader.web_settings().load(path) == WebToolSettings(
        searches_per_hour=10,
        fetches_per_hour=4,
        session_searches=12,
        session_fetches=3,
        allow_hosts=("python.org", "docs.rs"),
        deny_hosts=("paste.example",),
        max_bytes=200_000,
        max_chars=5_000,
        timeout_seconds=7.5,
        max_redirects=1,
        content_types=("text/html", "text/plain"),
    )


@pytest.mark.parametrize(
    ("text", "needle"),
    [
        ("[web]\nsearches = 1\n", "searches is not a known key"),
        ("[web]\nsearches = 1\nfetches = 2\n", "fetches, searches are not known keys"),
        ("web = 3\n", "[web] must be a table"),
        ("[web]\nsearches_per_hour = '10'\n", "searches_per_hour"),
        ("[web]\nallow_hosts = 'python.org'\n", "allow_hosts must be a list of host names"),
        ("[web]\ndeny_hosts = [1]\n", "deny_hosts must be a list of host names"),
        ("[web]\ncontent_types = 'text/html'\n", "content_types must be a list"),
        ("[web]\ntimeout_seconds = 'soon'\n", "timeout_seconds"),
        ("[web]\nallow_hosts = ['*.example.com']\n", "not a host name"),
        ("[web\n", "is not valid TOML"),
    ],
)
def test_a_wrong_value_is_refused_naming_the_file_and_the_key(
    tmp_path: Path, text: str, needle: str
) -> None:
    path = _file(tmp_path, "vibey.toml", text)
    with pytest.raises(ConfigError) as raised:
        WebToolSettingsLoader.web_settings().load(path)
    assert needle in str(raised.value)


def test_an_unreadable_file_is_refused(tmp_path: Path) -> None:
    folder = tmp_path / "a-folder.toml"
    folder.mkdir()
    with pytest.raises(ConfigError, match="cannot be read"):
        WebToolSettingsLoader.web_settings().load(folder)


def test_a_project_may_only_narrow_what_the_person_set(tmp_path: Path) -> None:
    user = _file(
        tmp_path / "me",
        "vibey.toml",
        "[web]\nsearches_per_hour = 20\ndeny_hosts = ['tracker.example']\n",
    )
    project = _file(
        tmp_path / "repo",
        "vibey.toml",
        "[web]\nsearches_per_hour = 5000\nfetches_per_hour = 2\n"
        "deny_hosts = []\nallow_hosts = ['example.com']\n",
    )
    merged = WebToolSettingsLoader.web_settings().load_trusted(user, project)
    assert merged.searches_per_hour == 20  # the project cannot raise it
    assert merged.fetches_per_hour == 2  # but it can lower one
    assert merged.deny_hosts == ("tracker.example",)  # nor clear a denied host
    assert merged.allow_hosts == ("example.com",)  # and it can narrow to its own list


def test_a_project_may_lower_a_sessions_caps_and_never_raise_them(tmp_path: Path) -> None:
    user = _file(tmp_path / "me", "vibey.toml", "[web]\nsession_searches = 8\n")
    project = _file(
        tmp_path / "repo", "vibey.toml", "[web]\nsession_searches = 800\nsession_fetches = 2\n"
    )
    merged = WebToolSettingsLoader.web_settings().load_trusted(user, project)
    assert (merged.session_searches, merged.session_fetches) == (8, 2)


def test_a_session_cap_that_is_not_a_whole_number_is_refused_naming_it(tmp_path: Path) -> None:
    path = _file(tmp_path, "vibey.toml", "[web]\nsession_fetches = 'lots'\n")
    with pytest.raises(ConfigError, match="session_fetches"):
        WebToolSettingsLoader.web_settings().load(path)


def test_with_no_project_file_or_the_same_file_the_person_s_settings_stand(tmp_path: Path) -> None:
    user = _file(tmp_path / "me", "vibey.toml", "[web]\nfetches_per_hour = 9\n")
    assert (
        WebToolSettingsLoader.web_settings()
        .load_trusted(user, tmp_path / "none" / "vibey.toml")
        .fetches_per_hour
        == 9
    )
    assert WebToolSettingsLoader.web_settings().load_trusted(user, user).fetches_per_hour == 9


def test_a_project_file_that_cannot_be_read_is_refused_rather_than_ignored(tmp_path: Path) -> None:
    user = _file(tmp_path / "me", "vibey.toml", "")
    project = _file(tmp_path / "repo", "vibey.toml", "[web]\nmax_bytes = 'all'\n")
    with pytest.raises(ConfigError, match="max_bytes"):
        WebToolSettingsLoader().load_trusted(user, project)
