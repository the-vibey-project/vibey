# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a loop service declares, and what a request may name of it (ADR-0139)."""

from pathlib import Path

import pytest

from tests.infrastructure.engine.services.test_local_run_executor import _request
from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.domain.engine.models.run_profile import RunProfile
from vibey.domain.engine.services.loop_profile_declaration import LoopProfileDeclaration
from vibey.domain.engine.services.loop_services_config_parser import LoopServicesConfigParser
from vibey.domain.engine.services.no_web_reasons import NoWebReasons
from vibey.domain.engine.services.run_profile_digest import RunProfileDigest
from vibey.domain.engine.services.run_protocol_codec import RunProtocolCodec
from vibey.infrastructure.engine.services.config_loader import ConfigLoader
from vibey.infrastructure.engine.services.loop_run_profiles import LoopRunProfiles
from vibey.infrastructure.engine.services.loop_run_web import LoopRunWeb

CONTAINER = {"level": "container", "image": "a:1", "gate_image": "b:1"}


def test_a_worktree_level_digests_the_same_said_or_not() -> None:
    digest = RunProfileDigest()
    assert digest.digest(None, None) == digest.digest({"level": "worktree"}, {})
    assert digest.digest(CONTAINER, None) != digest.digest(None, None)
    assert digest.digest(None, {"allow": ["A"]}) != digest.digest(None, {"allow": ["B"]})


def test_a_request_gets_only_the_profile_whose_digest_it_names(tmp_path: Path) -> None:
    profiles = LoopRunProfiles({"boxed": RunProfile("boxed", CONTAINER, {"allow": ["MY_KEY"]})})
    digest = RunProfileDigest().digest(CONTAINER, {"allow": ["MY_KEY"]})
    plain = _request(tmp_path)
    named = _request(tmp_path, profile="boxed", profile_digest=digest)

    assert profiles.reason_to_reject(plain) is None
    assert profiles.launcher_for(plain) is None
    assert profiles.environment_for(plain) is not None
    assert profiles.reason_to_reject(named) is None
    launcher = profiles.launcher_for(named)
    assert launcher is not None and launcher.level is IsolationLevel.CONTAINER
    assert profiles.environment_for(named) is not profiles.environment_for(plain)
    unknown = _request(tmp_path, profile="other", profile_digest=digest)
    assert "declares no profile" in str(profiles.reason_to_reject(unknown))
    stale = _request(tmp_path, profile="boxed", profile_digest="0" * 64)
    assert "does not declare what the project" in str(profiles.reason_to_reject(stale))


def test_a_malformed_profile_stops_the_service_at_start() -> None:
    with pytest.raises(ValueError, match="engine_environment"):
        LoopRunProfiles({"bad": RunProfile("bad", {}, {"nope": 1})})


def test_profiles_are_parsed_from_loop_services() -> None:
    parsed = LoopServicesConfigParser().parse(
        {"loop_services": {"profiles": {"boxed": {"isolation": CONTAINER}}}}
    )
    assert parsed.profiles["boxed"] == RunProfile("boxed", CONTAINER, {})


@pytest.mark.parametrize(
    "profiles",
    [1, {"a": 1}, {"a": {"gates": {}}}, {"a": {"isolation": 1}}],
)
def test_a_profile_table_of_another_shape_is_refused(profiles: object) -> None:
    with pytest.raises(ConfigError, match="loop_services.profiles"):
        LoopServicesConfigParser().parse({"loop_services": {"profiles": profiles}})


def test_the_project_names_its_profile(tmp_path: Path) -> None:
    declaration = LoopProfileDeclaration()
    assert declaration.name_from({}) is None
    assert declaration.name_from({"loop_profile": {"name": "boxed"}}) == "boxed"
    for bad in ("boxed", {"name": " "}, {"name": 1}, {"name": "a", "x": 1}):
        with pytest.raises(ValueError, match="loop_profile"):
            declaration.name_from({"loop_profile": bad})
    (tmp_path / "vibey.toml").write_text('[loop_profile]\nname = "boxed"\n')
    record = ConfigLoader.load_runtime_config_from_path(tmp_path / "vibey.toml")
    assert record == {"loop_profile": {"name": "boxed"}}


def test_the_new_request_fields_survive_the_wire_and_may_be_absent(tmp_path: Path) -> None:
    codec = RunProtocolCodec()
    full = _request(
        tmp_path,
        engine_id=EngineId.CLAUDELOOP.value,
        profile="boxed",
        profile_digest="d",
        web_token_file=str(tmp_path / "token"),
    )
    assert codec.decode(codec.encode(full)) == full
    body = codec.encode(_request(tmp_path))
    for key in ("profile", "profile_digest", "web_token_file", "web_reason"):
        del body[key]
    older = codec.decode(body)
    assert isinstance(older, RunRequest)
    assert (older.profile, older.web_token_file) == (None, None)


@pytest.mark.parametrize(
    "changes",
    [
        {"profile": "a"},
        {"profile_digest": "d"},
        {"web_token_file": "/t", "web_reason": "r"},
        {"web_token_file": "relative"},
    ],
)
def test_a_request_of_half_a_grant_is_refused(tmp_path: Path, changes: dict[str, str]) -> None:
    with pytest.raises(ValueError):
        _request(tmp_path, **changes)


class Hub:
    def __init__(self, url: str | None) -> None:
        self._url = url

    def url(self) -> str | None:
        return self._url


def test_web_access_comes_from_this_service_and_its_snapshots(tmp_path: Path) -> None:
    snapshots = tmp_path / "snapshots"
    token = snapshots / "run" / "token"
    web = LoopRunWeb(hub=Hub("http://127.0.0.1:8765"), snapshots=snapshots)
    granted = _request(tmp_path, web_token_file=str(token))
    reason = NoWebReasons.REASON_NAMES["no-token"]

    assert web.reason_to_reject(granted) is None
    env = web.environment(granted)
    assert env["VIBEY_WEB_TOKEN_FILE"] == str(token)
    assert env["VIBEY_HUB_URL"] == "http://127.0.0.1:8765"
    outside = _request(tmp_path, web_token_file="/etc/passwd")
    assert "snapshots" in str(web.reason_to_reject(outside))
    assert "snapshots" in str(LoopRunWeb(hub=None, snapshots=None).reason_to_reject(granted))
    said = _request(tmp_path, web_reason=reason)
    assert web.reason_to_reject(said) is None
    assert web.environment(said)["VIBEY_WEB_STATE"].startswith("none:")
    assert web.environment(_request(tmp_path))["VIBEY_WEB_STATE"].startswith("none:")
    invented = _request(tmp_path, web_reason="VIBEY_HUB_URL=evil")
    assert "fixed reasons" in str(web.reason_to_reject(invented))
    for hub in (None, Hub(None)):
        down = LoopRunWeb(hub=hub, snapshots=snapshots).environment(granted)
        assert down.keys() == {"VIBEY_WEB_STATE"}
