# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The declared release-channel registry and its template renderer (sub-doctrine 2.b)."""

import hashlib
from pathlib import Path

import pytest

from vibey.infrastructure.gh.models.channel_error import (
    ChannelError,
)
from vibey.infrastructure.gh.models.probe import Probe
from vibey.infrastructure.gh.services.channel import Channel
from vibey.infrastructure.gh.services.channel_registry import ChannelRegistry
from vibey.infrastructure.gh.services.channel_registry_loader import ChannelRegistryLoader
from vibey.infrastructure.gh.services.channel_renderer import ChannelRenderer
from vibey.infrastructure.gh.services.channels import Channels
from vibey.infrastructure.gh.services.interfaces.channel_interface import ChannelInterface
from vibey.infrastructure.gh.services.interfaces.channel_registry_interface import (
    ChannelRegistryInterface,
)
from vibey.infrastructure.gh.services.interfaces.channel_registry_loader_interface import (
    ChannelRegistryLoaderInterface,
)
from vibey.infrastructure.gh.services.interfaces.channel_renderer_interface import (
    ChannelRendererInterface,
)

TOP = {
    "schema": "1",
    "repository": '"acme/tool"',
    "governance_url": '"https://acme.example/governance/"',
    "governance_path": '"GOVERNANCE.md"',
    "release_tag": '"tool-v{version}"',
    "release_url": '"https://github.com/acme/tool/releases/download/tool-v{version}"',
    "committer_name": '"acme[bot]"',
    "committer_email": '"bot@acme.example"',
}

CHANNEL = {
    "name": '"aur"',
    "ecosystem": '"aur"',
    "publisher": '"in-tree"',
    "branches": '["main"]',
    "definition": '["packaging/aur/PKGBUILD"]',
    "excludes": '"The engine CLIs."',
    "enabled": "true",
    "probe_reason": '"No public version endpoint."',
}


def _channel(**over: str | None) -> str:
    merged = {**CHANNEL, **over}
    lines = ["[[channel]]"] + [f"{k} = {v}" for k, v in merged.items() if v is not None]
    return "\n".join(lines) + "\n"


def _registry(tmp_path: Path, channels: str = "", **top: str | None) -> Path:
    merged = {**TOP, **top}
    head = "\n".join(f"{k} = {v}" for k, v in merged.items() if v is not None)
    path = tmp_path / "channels.toml"
    path.write_text(head + "\n" + channels, encoding="utf-8")
    return path


def _load(tmp_path: Path, channels: str = "", **top: str | None) -> ChannelRegistry:
    return Channels.channel_registry_loader().load(_registry(tmp_path, channels, **top))


EVERY_PUBLISHER = "".join(
    [
        _channel(
            name='"w"',
            publisher='"workflow"',
            workflow='".github/workflows/r.yml"',
            job='"pypi"',
            probe='{ url = "https://pypi.example/{version}.json" }',
            probe_reason=None,
        ),
        _channel(name='"t"', publisher='"in-tree"'),
        _channel(name='"a"', publisher='"release-asset"', assets='["*.whl"]'),
        _channel(
            name='"g"',
            publisher='"git-push"',
            remote='"ssh://git@host/g.git"',
            files='{ "PKGBUILD" = "tmpl/PKGBUILD" }',
        ),
        _channel(
            name='"p"',
            publisher='"pull-request"',
            upstream='"acme/tap"',
            base='"main"',
            pr_title='"t"',
            pr_body='"b"',
            files='{ "f" = "t" }',
        ),
        _channel(name='"c"', publisher='"command"', commands='[["echo", "x"]]'),
    ]
)


def test_a_registry_with_every_publisher_loads(tmp_path: Path) -> None:
    registry = _load(tmp_path, EVERY_PUBLISHER)
    assert [c.publisher for c in registry.channels] == list(Channels.PUBLISHERS)
    assert registry.repository == "acme/tool"
    assert registry.source == tmp_path / "channels.toml"


def test_a_git_push_channel_round_trips_every_field(tmp_path: Path) -> None:
    channels = _channel(
        name='"aur"',
        publisher='"git-push"',
        credential='"AUR_SSH_PRIVATE_KEY"',
        grace_hours="3",
        runner='"macos-latest"',
        probe=(
            '{ url = "https://aur.example/rpc", json = "version", pattern = "v(\\\\d+)", '
            'accept = "application/json" }'
        ),
        probe_reason=None,
        files='{ "b" = "tb", "a" = "ta" }',
        remote='"ssh://aur@aur.example/tool.git"',
        push_branch='"master"',
        commit_message='"release {version}"',
        options='{ "z" = "1", "y" = "2" }',
    )
    channel = _load(tmp_path, channels).named("aur")
    assert channel == Channel(
        name="aur",
        ecosystem="aur",
        publisher="git-push",
        branches=("main",),
        definition=("packaging/aur/PKGBUILD",),
        excludes="The engine CLIs.",
        enabled=True,
        credential="AUR_SSH_PRIVATE_KEY",
        grace_hours=3,
        runner="macos-latest",
        probe=Probe(
            url="https://aur.example/rpc",
            json="version",
            pattern="v(\\d+)",
            accept="application/json",
        ),
        files=(("a", "ta"), ("b", "tb")),
        remote="ssh://aur@aur.example/tool.git",
        push_branch="master",
        commit_message="release {version}",
        options=(("y", "2"), ("z", "1")),
    )
    assert channel.option("z") == "1"
    assert channel.option("missing", "fallback") == "fallback"


def test_the_defaults_are_the_documented_ones(tmp_path: Path) -> None:
    channel = _load(tmp_path, _channel()).named("aur")
    assert (channel.grace_hours, channel.runner, channel.push_branch) == (
        24,
        "ubuntu-latest",
        "main",
    )
    assert (channel.commit_message, channel.branch_name) == (
        "vibey {version}",
        "{channel}-{version}",
    )
    assert channel.probe is None and channel.probe_reason == "No public version endpoint."


def test_enabled_for_keeps_declaration_order_and_skips_disabled_and_other_branches(
    tmp_path: Path,
) -> None:
    channels = (
        _channel(name='"one"', branches='["main", "develop"]')
        + _channel(name='"off"', enabled="false")
        + _channel(name='"dev"', branches='["develop"]')
        + _channel(name='"two"')
    )
    registry = _load(tmp_path, channels)
    assert [c.name for c in registry.enabled_for("main")] == ["one", "two"]
    assert [c.name for c in registry.enabled_for("develop")] == ["one", "dev"]


def test_named_raises_for_an_unknown_channel(tmp_path: Path) -> None:
    registry = _load(tmp_path, _channel())
    with pytest.raises(ChannelError) as raised:
        registry.named("nope")
    assert str(raised.value) == f"no channel named 'nope' in {registry.source}"


A_WORKFLOW = {"publisher": '"workflow"', "workflow": '"w.yml"', "job": '"j"'}
PROBE_OK = '{ url = "https://x.example/{version}" }'

TOP_CASES = [
    ("schema-2", {"schema": "2"}, "schema must be 1"),
    ("schema-bool", {"schema": "true"}, "schema must be 1"),
    ("schema-missing", {"schema": None}, "schema must be 1"),
    ("repository", {"repository": '"nope"'}, "repository must be owner/name"),
    ("repository-type", {"repository": "3"}, "repository must be owner/name"),
    ("governance-http", {"governance_url": '"http://x"'}, "governance_url must be an https:// URL"),
    (
        "release-http",
        {"release_url": '"http://x/{version}"'},
        "release_url must be an https:// URL",
    ),
    ("tag-version", {"release_tag": '"tool"'}, "release_tag must contain {version}"),
    ("url-version", {"release_url": '"https://x"'}, "release_url must contain {version}"),
    ("path", {"governance_path": '""'}, "governance_path must be a non-empty string"),
    ("name", {"committer_name": None}, "committer_name must be a non-empty string"),
    ("email", {"committer_email": "1"}, "committer_email must be a non-empty string"),
    ("unknown", {"surprise": "1"}, "unknown key 'surprise'"),
    ("channel-shape", {"channel": "1"}, "channel must be an array of tables"),
    ("channel-items", {"channel": "[1]"}, "channel must be an array of tables"),
]


@pytest.mark.parametrize(("top", "message"), [pytest.param(t, m, id=i) for i, t, m in TOP_CASES])
def test_the_loader_rejects_each_invalid_top_level(
    tmp_path: Path, top: dict[str, str | None], message: str
) -> None:
    path = _registry(tmp_path, **top)
    with pytest.raises(ChannelError) as raised:
        Channels.channel_registry_loader().load(path)
    assert str(raised.value) == f"{path}: {message}"


CHANNEL_CASES = [
    ("name-invalid", {"name": '"Bad"'}, "channel #0: name must match [a-z0-9][a-z0-9-]*"),
    ("name-missing", {"name": None}, "channel #0: name must match [a-z0-9][a-z0-9-]*"),
    ("ecosystem", {"ecosystem": '"Bad"'}, "ecosystem must match [a-z0-9][a-z0-9-]*"),
    (
        "publisher",
        {"publisher": '"carrier-pigeon"'},
        "publisher must be one of workflow, in-tree, release-asset, git-push, pull-request, command",
    ),
    ("branches-empty", {"branches": "[]"}, "branches must be a non-empty list of strings"),
    ("branches-type", {"branches": '"main"'}, "branches must be a non-empty list of strings"),
    ("definition-item", {"definition": '[""]'}, "definition must be a non-empty list of strings"),
    (
        "excludes",
        {"excludes": '""'},
        "excludes must say what the install does not include (sub-doctrine 2.b)",
    ),
    ("enabled", {"enabled": '"yes"'}, "enabled must be true or false"),
    (
        "credential-lower",
        {"credential": '"secret-value"'},
        "credential must be a secret NAME such as AUR_SSH_PRIVATE_KEY, never a value",
    ),
    (
        "credential-type",
        {"credential": "1"},
        "credential must be a secret NAME such as AUR_SSH_PRIVATE_KEY, never a value",
    ),
    (
        "grace-bool",
        {"grace_hours": "true"},
        "grace_hours must be a whole number of hours, 0 or more",
    ),
    (
        "grace-negative",
        {"grace_hours": "-1"},
        "grace_hours must be a whole number of hours, 0 or more",
    ),
    ("runner", {"runner": '""'}, "runner must be a non-empty string"),
    (
        "probe-neither",
        {"probe_reason": None},
        "declare a probe, or a probe_reason saying why its version cannot be read",
    ),
    ("probe-both", {"probe": PROBE_OK}, "declare a probe or a probe_reason, not both"),
    ("probe-table", {"probe": '"x"', "probe_reason": None}, "probe must be a table"),
    (
        "probe-url",
        {"probe": '{ url = "http://x/{version}" }', "probe_reason": None},
        "probe.url must be an https:// URL",
    ),
    (
        "probe-url-type",
        {"probe": "{ url = 1 }", "probe_reason": None},
        "probe.url must be an https:// URL",
    ),
    (
        "probe-no-version",
        {"probe": '{ url = "https://x.example/latest" }', "probe_reason": None},
        "a probe URL without {version} must read a value with json or pattern",
    ),
    (
        "probe-pattern-groups",
        {"probe": '{ url = "https://x/{version}", pattern = "(a)(b)" }', "probe_reason": None},
        "probe.pattern must compile with exactly one group",
    ),
    (
        "probe-pattern-invalid",
        {"probe": '{ url = "https://x/{version}", pattern = "(" }', "probe_reason": None},
        "probe.pattern must compile with exactly one group",
    ),
    (
        "probe-key",
        {"probe": '{ url = "https://x/{version}", sneaky = "1" }', "probe_reason": None},
        "unknown probe key 'sneaky'",
    ),
    (
        "probe-json-type",
        {"probe": '{ url = "https://x/{version}", json = 1 }', "probe_reason": None},
        "probe.json and probe.pattern must be strings",
    ),
    (
        "probe-accept-type",
        {"probe": '{ url = "https://x/{version}", accept = 1 }', "probe_reason": None},
        "probe.accept must be a string",
    ),
    ("files-type", {"files": '"x"'}, "files must be a table of strings"),
    ("files-value", {"files": "{ a = 1 }"}, "files must be a table of strings"),
    ("files-empty", {"files": '{ a = "" }'}, "files must be a table of strings"),
    ("options-value", {"options": "{ a = 1 }"}, "options must be a table of strings"),
    ("text-type", {"remote": "1"}, "remote must be a string"),
    ("assets-type", {"assets": '"x"'}, "assets must be a list of strings"),
    ("commands-type", {"commands": '"x"'}, "commands must be a list of lists of strings"),
    ("commands-item", {"commands": "[1]"}, "commands must be a list of lists of strings"),
    ("unknown", {"surprise": "1"}, "unknown key 'surprise'"),
    (
        "workflow-needs-workflow",
        {"publisher": '"workflow"', "job": '"j"'},
        "publisher workflow needs workflow",
    ),
    (
        "workflow-needs-job",
        {"publisher": '"workflow"', "workflow": '"w"'},
        "publisher workflow needs job",
    ),
    (
        "git-push-remote",
        {"publisher": '"git-push"', "files": '{ a = "b" }'},
        "publisher git-push needs remote",
    ),
    (
        "git-push-files",
        {"publisher": '"git-push"', "remote": '"r"'},
        "publisher git-push needs files",
    ),
    (
        "pr-upstream",
        {"publisher": '"pull-request"', "upstream": '"nope"'},
        "publisher pull-request needs upstream",
    ),
    (
        "pr-base",
        {"publisher": '"pull-request"', "upstream": '"a/b"'},
        "publisher pull-request needs base",
    ),
    (
        "pr-title",
        {"publisher": '"pull-request"', "upstream": '"a/b"', "base": '"m"'},
        "publisher pull-request needs pr_title",
    ),
    (
        "pr-body",
        {"publisher": '"pull-request"', "upstream": '"a/b"', "base": '"m"', "pr_title": '"t"'},
        "publisher pull-request needs pr_body",
    ),
    (
        "pr-files",
        {
            "publisher": '"pull-request"',
            "upstream": '"a/b"',
            "base": '"m"',
            "pr_title": '"t"',
            "pr_body": '"b"',
        },
        "publisher pull-request needs files",
    ),
    ("asset", {"publisher": '"release-asset"'}, "publisher release-asset needs assets"),
    ("command", {"publisher": '"command"'}, "publisher command needs commands"),
    (
        "command-empty",
        {"publisher": '"command"', "commands": "[[]]"},
        "publisher command needs commands",
    ),
]


@pytest.mark.parametrize(
    ("over", "message"), [pytest.param(o, m, id=i) for i, o, m in CHANNEL_CASES]
)
def test_the_loader_rejects_each_invalid_declaration(
    tmp_path: Path, over: dict[str, str | None], message: str
) -> None:
    path = _registry(tmp_path, _channel(**over))
    expected = message if message.startswith("channel #") else f"channel 'aur': {message}"
    with pytest.raises(ChannelError) as raised:
        Channels.channel_registry_loader().load(path)
    assert str(raised.value) == f"{path}: {expected}"


def test_a_repeated_name_is_refused_on_the_second_declaration(tmp_path: Path) -> None:
    path = _registry(tmp_path, _channel() + _channel())
    with pytest.raises(ChannelError) as raised:
        Channels.channel_registry_loader().load(path)
    assert str(raised.value) == f"{path}: channel 'aur': declared twice"


def test_an_unreadable_or_malformed_file_is_a_channel_error(tmp_path: Path) -> None:
    missing = tmp_path / "absent.toml"
    binary = tmp_path / "binary.toml"
    binary.write_bytes(b"\xff\xfe\x00")
    broken = tmp_path / "broken.toml"
    broken.write_text("schema = = 1", encoding="utf-8")
    for path in (missing, tmp_path, binary, broken):
        with pytest.raises(ChannelError) as raised:
            Channels.channel_registry_loader().load(path)
        assert str(raised.value).startswith(f"{path}: ")


def test_digests_are_sha256_of_each_artifact_and_empty_for_a_missing_directory(
    tmp_path: Path,
) -> None:
    artifacts = tmp_path / "dist"
    (artifacts / "nested").mkdir(parents=True)
    (artifacts / "tool-1.0.tar.gz").write_bytes(b"abc")
    assert Channels.channel_renderer().digests(artifacts) == {
        "tool-1.0.tar.gz": hashlib.sha256(b"abc").hexdigest()
    }
    assert Channels.channel_renderer().digests(tmp_path / "absent") == {}


def _rendering(tmp_path: Path) -> tuple[ChannelRegistry, Channel]:
    registry = _load(tmp_path, _channel(name='"brew"', excludes='"No engines."'))
    return registry, registry.named("brew")


def test_render_text_replaces_every_token(tmp_path: Path) -> None:
    registry, channel = _rendering(tmp_path)
    digest = hashlib.sha256(b"abc").hexdigest()
    text = (
        "v=@VERSION@ g=@GOVERNANCE_URL@ e=@EXCLUDES@ u=@RELEASE_URL@ t=@RELEASE_TAG@ "
        "s=@SHA256:tool-{version}.tar.gz@ mail=me@acme.example"
    )
    rendered = Channels.channel_renderer().render_text(
        text,
        registry=registry,
        channel=channel,
        version="1.2.3",
        digests={"tool-1.2.3.tar.gz": digest},
    )
    assert rendered == (
        "v=1.2.3 g=https://acme.example/governance/ e=No engines. "
        "u=https://github.com/acme/tool/releases/download/tool-v1.2.3 t=tool-v1.2.3 "
        f"s={digest} mail=me@acme.example"
    )


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("@FOO@", "<text>: unknown token @FOO@"),
        ("@VERSION:x@", "<text>: unknown token @VERSION:x@"),
        ("@SHA256@", "<text>: unknown token @SHA256@"),
        ("@SHA256:nope@", "<text>: no release artifact named nope"),
    ],
)
def test_render_text_refuses_an_unknown_token_and_a_missing_artifact(
    tmp_path: Path, text: str, message: str
) -> None:
    registry, channel = _rendering(tmp_path)
    with pytest.raises(ChannelError) as raised:
        Channels.channel_renderer().render_text(
            text, registry=registry, channel=channel, version="1", digests={}
        )
    assert str(raised.value) == message


def test_render_channel_writes_each_destination_with_its_version_expanded(tmp_path: Path) -> None:
    channels = _channel(
        name='"brew"',
        publisher='"git-push"',
        remote='"r"',
        files='{ "Formula/tool.rb" = "tmpl/tool.rb", "manifests/{version}/x.yaml" = "tmpl/x.yaml" }',
    )
    registry = _load(tmp_path, channels)
    root, artifacts, out = tmp_path / "root", tmp_path / "dist", tmp_path / "out"
    (root / "tmpl").mkdir(parents=True)
    (root / "tmpl" / "tool.rb").write_text("version @VERSION@\n", encoding="utf-8")
    (root / "tmpl" / "x.yaml").write_text("sha @SHA256:tool.tar.gz@\n", encoding="utf-8")
    artifacts.mkdir()
    (artifacts / "tool.tar.gz").write_bytes(b"abc")
    written = Channels.channel_renderer().render_channel(
        registry,
        registry.named("brew"),
        version="2.0.0",
        artifacts=artifacts,
        root=root,
        out=out,
    )
    assert written == (out / "Formula/tool.rb", out / "manifests/2.0.0/x.yaml")
    assert written[0].read_text(encoding="utf-8") == "version 2.0.0\n"
    assert written[1].read_text(encoding="utf-8") == f"sha {hashlib.sha256(b'abc').hexdigest()}\n"


def test_render_channel_names_a_missing_template(tmp_path: Path) -> None:
    channels = _channel(
        name='"brew"', publisher='"git-push"', remote='"r"', files='{ "a" = "tmpl/absent" }'
    )
    registry = _load(tmp_path, channels)
    with pytest.raises(ChannelError) as raised:
        Channels.channel_renderer().render_channel(
            registry,
            registry.named("brew"),
            version="1",
            artifacts=tmp_path,
            root=tmp_path,
            out=tmp_path / "out",
        )
    assert str(raised.value) == "tmpl/absent: template not found"


@pytest.mark.parametrize("template", ["../outside", "/etc/hosts"])
def test_render_channel_refuses_a_template_outside_root(tmp_path: Path, template: str) -> None:
    channels = _channel(
        name='"brew"',
        publisher='"git-push"',
        remote='"r"',
        files=f'{{ "a" = "{template}" }}',
    )
    registry = _load(tmp_path, channels)
    root = tmp_path / "root"
    root.mkdir()
    with pytest.raises(ChannelError) as raised:
        Channels.channel_renderer().render_channel(
            registry,
            registry.named("brew"),
            version="1",
            artifacts=tmp_path,
            root=root,
            out=tmp_path / "out",
        )
    assert str(raised.value) == f"{template}: template escapes the root directory"


@pytest.mark.parametrize("destination", ["../escape", "/abs/escape"])
def test_render_channel_refuses_a_destination_outside_out(tmp_path: Path, destination: str) -> None:
    channels = _channel(
        name='"brew"',
        publisher='"git-push"',
        remote='"r"',
        files=f'{{ "{destination}" = "t" }}',
    )
    registry = _load(tmp_path, channels)
    (tmp_path / "t").write_text("x", encoding="utf-8")
    with pytest.raises(ChannelError) as raised:
        Channels.channel_renderer().render_channel(
            registry,
            registry.named("brew"),
            version="1",
            artifacts=tmp_path,
            root=tmp_path,
            out=tmp_path / "out",
        )
    assert str(raised.value) == f"{destination}: destination escapes the output directory"


def test_the_defaults_satisfy_their_interfaces(tmp_path: Path) -> None:
    registry = _load(tmp_path, _channel(probe=PROBE_OK, probe_reason=None))
    channel = registry.named("aur")
    assert isinstance(Channels.channel_registry_loader(), ChannelRegistryLoaderInterface)
    assert isinstance(Channels.channel_renderer(), ChannelRendererInterface)
    assert isinstance(ChannelRegistryLoader(), ChannelRegistryLoaderInterface)
    assert isinstance(ChannelRenderer(), ChannelRendererInterface)
    assert isinstance(registry, ChannelRegistryInterface)
    assert isinstance(channel, ChannelInterface)
    assert channel.probe is not None and isinstance(channel.probe, Probe)
    assert isinstance(ChannelError("x"), ChannelError)
