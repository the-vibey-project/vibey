# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`[platform]`, the forge-neutral nouns, and the selector that turns one into an adapter.

`[platform]` is live configuration, not a table waiting for a reader: `kind` chooses the
adapter the clean-repo survey asks, `host` reaches the selected forge, and repository
identity plus token environment names are bound before an API call is made.
"""

from __future__ import annotations

import dataclasses
import re
import sys
from pathlib import Path

import pytest

from vibey.infrastructure.gh.contracts.change_request import ChangeRequest
from vibey.infrastructure.gh.models.check_result import CheckResult
from vibey.infrastructure.gh.models.forge_comment import ForgeComment
from vibey.infrastructure.gh.models.forge_kind import ForgeKind
from vibey.infrastructure.gh.models.forge_label import ForgeLabel
from vibey.infrastructure.gh.models.forge_release import ForgeRelease
from vibey.infrastructure.gh.models.forge_repository import ForgeRepository
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.models.protected_ref import ProtectedRef
from vibey.infrastructure.gh.services.bitbucket_forge import BitbucketForge
from vibey.infrastructure.gh.services.bitbucket_transport import BitbucketTransport
from vibey.infrastructure.gh.services.finding import Finding
from vibey.infrastructure.gh.services.forge_selector import ForgeSelector
from vibey.infrastructure.gh.services.forgejo_forge import ForgejoForge
from vibey.infrastructure.gh.services.forgejo_transport import ForgejoTransport
from vibey.infrastructure.gh.services.gh_transport import GhTransport
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
    ForgeAdapterInterface,
)
from vibey.infrastructure.gh.services.interfaces.forge_selector_interface import (
    ForgeSelectorInterface,
)
from vibey.infrastructure.gh.services.platform_config import PlatformConfig
from vibey.infrastructure.gh.services.tidy_report import TidyReport


def _config(root: Path, text: str) -> GhConfig:
    (root / ".vibey-gh.toml").write_text(text, encoding="utf-8")
    return InfrastructureGhConfig.load_config(root)


# ----------------------------------------------------------------------- the nouns


def test_the_standard_names_four_forges():
    assert [kind.value for kind in ForgeKind] == ["github", "gitlab", "forgejo", "bitbucket"]
    assert ForgeKind("gitlab") is ForgeKind.GITLAB
    assert ForgeKind("bitbucket") is ForgeKind.BITBUCKET


def test_a_repository_is_named_by_its_whole_namespace():
    project = ForgeRepository(ForgeKind.GITLAB, "gitlab.example", "group/subgroup", "tool")
    assert project.full_name == "group/subgroup/tool"


def test_a_release_is_known_by_its_tag_or_else_its_title():
    assert ForgeRelease(tag="v1", name="One").label == "v1"
    assert ForgeRelease(tag="", name="Untitled").label == "Untitled"
    assert ForgeRelease(tag="") == ForgeRelease(tag="", name="", draft=False)


def test_an_unfinished_check_has_no_conclusion_to_mistake_for_a_pass():
    assert CheckResult(name="CI", head_sha="abc").conclusion == ""


@pytest.mark.parametrize(
    "noun",
    [
        ChangeRequest(number=7, head_ref="topic", head_sha="abc", base_ref="develop"),
        ForgeComment(id="IC_1", author="someone", body="hello"),
        CheckResult(name="CI", head_sha="abc", conclusion="success"),
        ForgeRelease(tag="v1"),
        ForgeLabel(name="bug"),
        ProtectedRef(ref="main"),
        ForgeRepository(ForgeKind.GITHUB, "github.com", "o", "r"),
    ],
)
def test_every_noun_is_a_value_that_cannot_be_changed_in_place(noun):
    field = dataclasses.fields(noun)[0].name
    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(noun, field, "changed")


# --------------------------------------------------------------------- `[platform]`


def test_the_default_platform_is_the_sovereign_forgejo_on_its_own_host(tmp_path):
    cfg = InfrastructureGhConfig.load_config(tmp_path)
    assert cfg.platform == PlatformConfig(kind="forgejo", host="")


def test_the_platform_table_is_read(tmp_path):
    cfg = _config(
        tmp_path,
        '[platform]\nkind = "github"\nhost = "ghe.example.com:8443"\n',
    )
    assert cfg.platform == PlatformConfig(kind="github", host="ghe.example.com:8443")


def test_paid_forges_are_declared_only(tmp_path):
    cfg = _config(
        tmp_path,
        '[platform]\nkind = "github"\nrepository = "group/tool"\ntoken_env = "FORGE_TOKEN"\n',
    )
    assert cfg.platform.kind == "github"
    assert cfg.platform.repository == "group/tool"
    assert cfg.platform.token_env == "FORGE_TOKEN"


@pytest.mark.parametrize("kind", ["gitlab", "forgejo"])
def test_adapted_forges_are_accepted_at_load(tmp_path, kind):
    cfg = _config(
        tmp_path,
        f'[platform]\nkind = "{kind}"\nrepository = "group/tool"\ntoken_env = "FORGE_TOKEN"\n',
    )
    assert cfg.platform.kind == kind
    assert cfg.platform.repository == "group/tool"
    assert cfg.platform.token_env == "FORGE_TOKEN"


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("repository", "/owner/name", "platform.repository"),
        ("repository", "owner/", "platform.repository"),
        ("repository", "owner name", "platform.repository"),
        ("token_env", "not-a-variable", "platform.token_env"),
    ],
)
def test_platform_rejects_unusable_repository_and_secret_configuration(field, value, message):
    with pytest.raises(ValueError, match=message):
        PlatformConfig(**{field: value})


@pytest.mark.parametrize("kind", ["GitHub", "", 3])
def test_a_forge_the_standard_does_not_name_is_refused(kind):
    with pytest.raises(
        ValueError, match="platform.kind must be one of github, gitlab, forgejo, bitbucket"
    ):
        PlatformConfig(kind=kind)  # type: ignore[arg-type]


def test_bitbucket_loads_and_every_named_forge_has_an_adapter():
    assert PlatformConfig(kind="bitbucket").kind == "bitbucket"
    assert {ForgeKind(kind) for kind in InfrastructureGhConfig.ADAPTED_PLATFORM_KINDS} == set(
        ForgeKind
    )


@pytest.mark.parametrize(
    "host",
    [
        "https://ghe.example.com",
        "ghe.example.com/api",
        "ghe example",
        " ghe",
        "-ghe",
        443,
    ],
)
def test_a_host_is_a_bare_host_name(host):
    with pytest.raises(ValueError, match="platform.host must be empty"):
        PlatformConfig(host=host)  # type: ignore[arg-type]


def test_an_empty_host_is_the_adapters_own_default():
    assert PlatformConfig().host == ""
    assert PlatformConfig().kind == "forgejo"


def test_doctor_knows_every_platform_key_and_names_a_stray(tmp_path):
    (tmp_path / ".vibey-gh.toml").write_text(
        '[pr_automation]\nenabled = false\n[platform]\nkind = "github"\nhost = "github.com"\n',
        encoding="utf-8",
    )
    assert not [f for f in Finding.diagnose(root=tmp_path) if "platform" in f.message]
    (tmp_path / ".vibey-gh.toml").write_text(
        '[pr_automation]\nenabled = false\n[platform]\nforge = "github"\n', encoding="utf-8"
    )
    messages = [f.message for f in Finding.diagnose(root=tmp_path)]
    assert "[platform] forge is not a key vibey-gh reads; it is silently ignored" in messages


# ----------------------------------------------------------------------- selection


def test_the_selector_is_the_declared_seam_and_adapts_exactly_what_config_accepts():
    selector = ForgeSelector()
    assert isinstance(selector, ForgeSelectorInterface)
    assert selector.kinds == {
        ForgeKind(kind) for kind in InfrastructureGhConfig.ADAPTED_PLATFORM_KINDS
    }


def test_the_default_sovereign_selection_is_the_self_hosted_forgejo(tmp_path):
    forge = ForgeSelector().select(GhConfig(root=tmp_path))
    assert isinstance(forge, ForgeAdapterInterface)
    assert forge == ForgejoForge(
        root=tmp_path,
        transport=ForgejoTransport(host="forgejo.local", token=""),
    )


def test_github_on_github_com_leaves_gh_to_find_its_own_host(tmp_path):
    cfg = _config(tmp_path, '[platform]\nkind = "github"\n')
    forge = ForgeSelector().select(cfg)
    assert isinstance(forge, ForgeAdapterInterface)
    assert forge == GitHubForge(root=tmp_path, transport=GhTransport(host=None))


def test_bitbucket_is_selected_with_its_cloud_host_and_the_named_token(tmp_path, monkeypatch):
    monkeypatch.setenv("BB_TOKEN", "app-token")
    cfg = _config(
        tmp_path,
        '[platform]\nkind = "bitbucket"\nrepository = "ws/repo"\ntoken_env = "BB_TOKEN"\n',
    )
    forge = ForgeSelector().select(cfg)
    assert isinstance(forge, ForgeAdapterInterface)
    assert forge == BitbucketForge(
        root=tmp_path,
        repository="ws/repo",
        transport=BitbucketTransport(host="api.bitbucket.org", token="app-token"),
    )


def test_bitbucket_takes_a_self_managed_host_and_no_token_when_none_is_named(tmp_path):
    cfg = _config(tmp_path, '[platform]\nkind = "bitbucket"\nhost = "bb.example.com"\n')
    forge = ForgeSelector().select(cfg)
    assert forge == BitbucketForge(
        root=tmp_path, transport=BitbucketTransport(host="bb.example.com", token="")
    )


def test_any_other_host_pins_gh_to_it(tmp_path):
    cfg = _config(
        tmp_path,
        '[platform]\nkind = "github"\nhost = "ghe.example.com"\n',
    )
    forge = ForgeSelector().select(cfg)
    assert forge == GitHubForge(root=tmp_path, transport=GhTransport(host="ghe.example.com"))


def test_a_kind_the_selector_cannot_build_is_refused_with_the_same_sentence(tmp_path):
    with pytest.raises(ValueError) as refused:
        ForgeSelector(adapters={}).select(GhConfig(root=tmp_path))
    assert str(refused.value) == PlatformConfig.not_adapted("forgejo")


def test_the_selector_builds_whatever_adapter_is_registered_for_the_kind(tmp_path):
    built: list[GhConfig] = []

    def factory(cfg: GhConfig) -> ForgeAdapterInterface:
        built.append(cfg)
        return GitHubForge(root="elsewhere")

    cfg = _config(tmp_path, '[platform]\nkind = "github"\ntoken_env = "FORGE_TOKEN"\n')
    forge = ForgeSelector(adapters={ForgeKind.GITHUB: factory}).select(cfg)
    assert forge == GitHubForge(root="elsewhere") and built == [cfg]


def test_unenabled_platform_factories_still_build_their_injected_seams(tmp_path):
    from vibey.infrastructure.gh.services.forgejo_forge import ForgejoForge
    from vibey.infrastructure.gh.services.forgejo_transport import ForgejoTransport
    from vibey.infrastructure.gh.services.git_lab_forge import GitLabForge
    from vibey.infrastructure.gh.services.git_lab_transport import GitLabTransport

    cfg = GhConfig(root=tmp_path)
    gitlab = ForgeSelector._gitlab(cfg)
    forgejo = ForgeSelector._forgejo(cfg)
    assert isinstance(gitlab, GitLabForge)
    assert isinstance(gitlab.transport, GitLabTransport)
    assert isinstance(forgejo, ForgejoForge)
    assert isinstance(forgejo.transport, ForgejoTransport)


def test_selector_binds_an_explicit_repository_and_reads_one_from_origin(tmp_path):
    explicit = _config(
        tmp_path,
        '[platform]\nkind = "gitlab"\nrepository = "group/subgroup/tool"\n',
    )
    selected = ForgeSelector._gitlab(explicit)
    assert selected.repository == "group/subgroup/tool"

    import subprocess

    subprocess.run(["git", "init", "-q", str(tmp_path / "repo")], check=True)
    repo = tmp_path / "repo"
    subprocess.run(
        ["git", "remote", "add", "origin", "git@gitlab.example:group/tool.git"],
        cwd=repo,
        check=True,
    )
    from vibey.infrastructure.gh.models.gh_config import GhConfig

    assert ForgeSelector._forgejo(GhConfig(root=repo)).repository == "group/tool"

    subprocess.run(
        ["git", "remote", "set-url", "origin", "https://github.example/group/tool.git"],
        cwd=repo,
        check=True,
    )
    assert ForgeSelector._github(GhConfig(root=repo)).repository == ""


# --------------------------------------------------------- the host reaches the client


@pytest.fixture
def echoing_gh(tmp_path, monkeypatch) -> None:
    """A `gh` that prints the `GH_HOST` it was started with, and nothing else."""
    bin_dir = tmp_path / "echo-bin"
    bin_dir.mkdir()
    executable = bin_dir / "gh"
    executable.write_text(
        f"#!{sys.executable}\nimport os, sys\n"
        "sys.stdout.write(os.environ.get('GH_HOST', '<unset>'))\n"
    )
    executable.chmod(0o755)
    monkeypatch.setenv("PATH", str(bin_dir))


def test_a_pinned_host_reaches_gh_as_gh_host(echoing_gh, monkeypatch):
    monkeypatch.setenv("GH_HOST", "ambient.example")
    assert GhTransport(host="ghe.example.com").run(["api", "user"]).stdout == "ghe.example.com"


def test_no_host_leaves_the_environment_as_it_was(echoing_gh, monkeypatch):
    monkeypatch.delenv("GH_HOST", raising=False)
    assert GhTransport().run(["api", "user"]).stdout == "<unset>"
    monkeypatch.setenv("GH_HOST", "ambient.example")
    assert GhTransport().run(["api", "user"]).stdout == "ambient.example"


# ------------------------------------------------ the survey asks whichever forge it is given


class Forge:
    """A forge double: the survey must reach it through the two verbs and nothing else."""

    def __init__(self, heads: frozenset[str], releases: tuple[ForgeRelease, ...]) -> None:
        self.heads, self.listed = heads, releases
        self.asked: list[tuple[str, int]] = []

    def open_change_request_heads(self, *, limit: int) -> tuple[frozenset[str], str]:
        self.asked.append(("heads", limit))
        return self.heads, ""

    def releases(self, *, limit: int) -> tuple[tuple[ForgeRelease, ...], str]:
        self.asked.append(("releases", limit))
        return self.listed, ""


def test_the_survey_is_forge_neutral(fake_gh, tmp_path):
    """Handed a forge, the survey asks it and never runs `gh` at all."""
    import subprocess

    origin = tmp_path / "o.git"
    subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True)
    work = tmp_path / "w"
    subprocess.run(["git", "clone", "-q", str(origin), str(work)], check=True)
    for args in (
        ("config", "user.email", "t@example.com"),
        ("config", "user.name", "t"),
        ("commit", "-q", "--allow-empty", "-m", "base"),
        ("branch", "-M", "develop"),
        ("push", "-qu", "origin", "develop"),
        ("push", "-q", "origin", "develop:main"),
        ("push", "-q", "origin", "develop:landed"),
        ("push", "-q", "origin", "develop:live"),
    ):
        subprocess.run(["git", *args], cwd=work, check=True, capture_output=True)
    forge = Forge(frozenset({"live"}), (ForgeRelease(tag="v2", draft=True), ForgeRelease("v1")))
    report = TidyReport.survey(GhConfig(root=work), local=False, refresh=False, forge=forge)
    assert forge.asked == [("heads", 200), ("releases", 100)]
    assert report.remote_merged == ("landed",)
    assert report.draft_releases == ("v2",)
    assert fake_gh.invocations() == []


# ----------------------------------------------- `kind = "paid"`: 8.b's default paid forge

_PAID_NOTE = "platform.kind = 'paid' resolves to 'github': GitHub is 8.b's default paid forge"


def test_paid_declares_the_default_paid_forge(tmp_path):
    assert _config(tmp_path, '[platform]\nkind = "paid"\n').platform.kind == "github"


def test_paid_resolves_in_the_constructor_too():
    assert PlatformConfig(kind="paid") == PlatformConfig(kind="github")


def test_paid_keeps_the_rest_of_the_table(tmp_path):
    platform = _config(
        tmp_path,
        '[platform]\nkind = "paid"\nhost = "ghe.example.com"\nrepository = "o/n"\n',
    ).platform

    assert (platform.kind, platform.host, platform.repository) == (
        "github",
        "ghe.example.com",
        "o/n",
    )


def test_the_default_forge_stays_sovereign(tmp_path):
    assert InfrastructureGhConfig.load_config(tmp_path).platform.kind == "forgejo"


def test_paid_is_exact():
    with pytest.raises(ValueError, match=re.escape("or 'paid' for 8.b's default paid forge")):
        PlatformConfig(kind="Paid")


def test_the_paid_default_is_an_adapted_forge():
    assert (
        InfrastructureGhConfig.PAID_DEFAULT_PLATFORM_KIND
        in InfrastructureGhConfig.ADAPTED_PLATFORM_KINDS
    )


@pytest.mark.parametrize(
    ("text", "note"),
    [
        ('[platform]\nkind = "paid"\n', _PAID_NOTE),
        ('[platform]\nkind = "github"\n', ""),
        ("[platform]\n", ""),
        ('platform = "paid"\n', ""),
        (None, ""),
    ],
)
def test_the_declaration_note(tmp_path, text, note):
    if text is not None:
        (tmp_path / ".vibey-gh.toml").write_text(text, encoding="utf-8")

    assert PlatformConfig.declaration_note_for(tmp_path) == note


@pytest.mark.parametrize(("kind", "notes"), [("paid", [_PAID_NOTE]), ("github", [])])
def test_doctor_reports_the_paid_resolution_as_info(tmp_path, kind, notes):
    (tmp_path / ".vibey-gh.toml").write_text(f'[platform]\nkind = "{kind}"\n', encoding="utf-8")

    findings = Finding.diagnose(root=tmp_path, env={})

    assert [
        f.message for f in findings if f.severity == "info" and "platform.kind" in f.message
    ] == (notes)
    assert not any("platform" in f.message for f in findings if f.severity == "error")
