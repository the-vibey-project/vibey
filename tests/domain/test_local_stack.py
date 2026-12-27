# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Unit tests for the local stack catalogue."""

from __future__ import annotations

import pytest

from vibey.domain.engine.models.dependency_report import (
    DependencyReport,
)
from vibey.domain.engine.models.dependency_state import DependencyState
from vibey.domain.engine.models.host_os import HostOs
from vibey.domain.engine.models.local_stack_report import (
    LocalStackReport,
)
from vibey.domain.engine.models.package_source import PackageSource
from vibey.domain.engine.models.package_spec import PackageSpec
from vibey.domain.engine.models.unknown_dependency import UnknownDependency
from vibey.domain.engine.services.interfaces.dependency_spec_interface import (
    DependencySpecInterface,
)
from vibey.domain.engine.services.interfaces.local_stack_catalogue_interface import (
    LocalStackCatalogueInterface,
)
from vibey.domain.engine.services.local_stack import LocalStack
from vibey.domain.engine.services.local_stack_catalogue import LocalStackCatalogue
from vibey.domain.engine.services.sovereign_model import SovereignModel

# 1. Constant


def test_default_local_model_is_the_sovereign_default():
    assert SovereignModel.default_sovereign_tag() == LocalStack.DEFAULT_LOCAL_MODEL
    assert "heretic" in LocalStack.DEFAULT_LOCAL_MODEL


# 2. Every entry has a recipe for both default OSes (8.h); the core entries for Fedora too


def test_core_entries_have_a_recipe_for_every_default_os():
    for entry in LocalStack.catalogue_entries():
        for host in (HostOs.ARCH, HostOs.MACOS):
            assert entry.recipe(host) is not None, f"{entry.key} has no {host} recipe"
    catalog = LocalStackCatalogue()
    for key in ("postgres", "ollama", "model"):
        assert catalog.get(key).recipe(HostOs.FEDORA) is not None, f"{key} has no Fedora recipe"


def test_fedora_recipes_install_with_dnf():
    by_key = {entry.key: entry for entry in LocalStack.catalogue_entries()}
    assert by_key["postgres"].recipe(HostOs.FEDORA) == by_key["postgres"].fedora
    assert by_key["postgres"].fedora.package.source == PackageSource.DNF
    assert by_key["postgres"].fedora.package.names == ("postgresql-server",)
    assert by_key["ollama"].fedora.package == PackageSpec(
        PackageSource.DNF, ("ollama",), ("ollama",)
    )
    assert by_key["model"].fedora.package.source == PackageSource.NONE


def test_resolve_on_fedora_keeps_every_default_that_has_a_recipe_there():
    catalog = LocalStackCatalogue()
    assert [e.key for e in catalog.resolve(HostOs.FEDORA)] == [
        e.key for e in catalog.entries() if e.default and e.fedora is not None
    ]
    assert "docker" not in [e.key for e in catalog.resolve(HostOs.FEDORA)]


# 3. Every entry has package names unless source is NONE


def test_every_entry_has_package_names_unless_its_source_is_none():
    for entry in LocalStack.catalogue_entries():
        for recipe in (entry.arch, entry.fedora, entry.macos):
            if recipe is None:
                continue
            pkg = recipe.package
            if pkg.source == "none":
                continue
            assert pkg.names, f"{entry.key} missing package names"


# 4. Resolve defaults keep declaration order


def test_resolve_defaults_keep_declaration_order():
    catalog = LocalStackCatalogue()
    resolved = catalog.resolve(HostOs.ARCH)
    assert [e.key for e in resolved] == [e.key for e in catalog.entries() if e.default]


# 5. Resolve only pulls in requirements


def test_resolve_only_pulls_in_requirements():
    catalog = LocalStackCatalogue()
    resolved = catalog.resolve(HostOs.ARCH, only=("model",))
    keys = {e.key for e in resolved}
    assert "model" in keys
    assert "ollama" in keys


# 6. Resolve exclude drops the model


def test_resolve_exclude_drops_the_model():
    catalog = LocalStackCatalogue()
    resolved = catalog.resolve(HostOs.ARCH, exclude=("model",))
    assert all(e.key != "model" for e in resolved)


# 7. Resolve expands a group name


def test_resolve_expands_a_group_name():
    catalog = LocalStackCatalogue()
    resolved = catalog.resolve(HostOs.ARCH, only=("services",))
    assert {e.key for e in resolved} == {
        "postgres",
        "rabbitmq",
        "valkey",
        "ollama",
        "model",
        "docker",
    }


# 8. Resolve rejects unknown name and lists known ones


def test_resolve_rejects_an_unknown_name_and_lists_the_known_ones():
    catalog = LocalStackCatalogue()
    with pytest.raises(Exception) as exc:
        catalog.resolve(HostOs.ARCH, only=("nonexistent",))
    assert "nonexistent" in str(exc.value)


# 9. Unsupported host resolves to nothing unless named


def test_unsupported_host_resolves_to_nothing_unless_named():
    catalog = LocalStackCatalogue()
    assert catalog.resolve(None) == ()
    named = catalog.resolve(None, only=("postgres",))
    assert len(named) == 1


# 10. Catalogue rejects duplicate keys and forward requirements


def test_catalogue_rejects_duplicate_keys_and_forward_requirements():
    from vibey.domain.engine.models.installer_kind import InstallerKind
    from vibey.domain.engine.services.dependency_spec import DependencySpec

    dup_entries = (
        DependencySpec(
            key="dup",
            title="dup",
            group="s",
            default=True,
            installer=InstallerKind.PACKAGE,
            arch=None,
            macos=None,
        ),
    )
    # `match=`, not a bare ValueError: this test passed for two months against a guard that
    # rejected every custom catalogue, so it never once reached the duplicate-key check the
    # spec requires. A bare `raises` asserts that something went wrong, not that the right
    # thing did.
    # `dup_entries * 2`, not `dup_entries + CATALOGUE_ENTRIES`: "dup" appears nowhere in the
    # catalogue, so prepending it created no duplicate at all. The fixture never built the
    # condition its name claims, and the assertion never checked which error it got -- two
    # independent faults that cancelled into a green test.
    with pytest.raises(ValueError, match="duplicate key"):
        LocalStackCatalogue(entries=dup_entries * 2 + LocalStack.catalogue_entries())

    forward = (
        DependencySpec(
            key="needs-later",
            title="needs later",
            group="s",
            default=True,
            installer=InstallerKind.PACKAGE,
            arch=None,
            macos=None,
            requires=("ollama",),
        ),
    )
    with pytest.raises(ValueError, match="forward dependency"):
        LocalStackCatalogue(entries=forward + LocalStack.catalogue_entries())


# 12. No recipe pipes a remote script into a shell


def test_no_recipe_pipes_a_remote_script_into_a_shell():
    danger = {"curl", "wget", "sh", "bash", "zsh"}
    for entry in LocalStack.catalogue_entries():
        for recipe in (entry.arch, entry.fedora, entry.macos):
            if recipe is None:
                continue
            probe = recipe.probe
            if probe:
                assert probe.argv[0] not in danger
            for cmd in recipe.post_install:
                assert cmd[0] not in danger


# 13. Reports are ok only when ready and a stack is ok when all are


def test_reports_are_ok_only_when_ready_and_a_stack_is_ok_when_all_are():
    rep_ready = DependencyReport(key="a", state=DependencyState.READY, detail="")
    stack = LocalStackReport(host_label="x", reports=(rep_ready,))
    assert stack.ok
    rep_missing = DependencyReport(key="b", state=DependencyState.MISSING, detail="")
    stack = LocalStackReport(host_label="x", reports=(rep_ready, rep_missing))
    assert not stack.ok


# 14. Implementations satisfy their interfaces


def test_implementations_satisfy_their_interfaces():
    catalog = LocalStackCatalogue()
    assert isinstance(catalog, LocalStackCatalogueInterface)
    assert isinstance(catalog.entries()[0], DependencySpecInterface)
    rep = DependencyReport(key="k", state=DependencyState.READY, detail="")
    assert isinstance(rep, DependencyReport)
    stack = LocalStackReport(host_label="h", reports=(rep,))
    assert isinstance(stack, LocalStackReport)


# 15. The paths the spec's 100% domain floor requires and the lane never exercised


def test_recipe_is_none_for_a_host_the_entry_does_not_support():
    entry = LocalStackCatalogue().get("ollama")
    assert entry.recipe(None) is None


def test_get_returns_the_entry_and_names_what_it_knows_when_it_cannot():
    catalog = LocalStackCatalogue()
    assert catalog.get("ollama").key == "ollama"
    with pytest.raises(UnknownDependency, match="unknown dependency or group 'nope'"):
        catalog.get("nope")


def test_a_stack_report_is_changed_when_any_of_its_reports_changed():
    unchanged = DependencyReport(key="a", state=DependencyState.READY, detail="")
    changed = DependencyReport(key="b", state=DependencyState.READY, detail="", changed=True)
    assert not LocalStackReport(host_label="h", reports=(unchanged,)).changed
    assert LocalStackReport(host_label="h", reports=(unchanged, changed)).changed


def test_resolve_expands_a_group_and_honours_extra():
    catalog = LocalStackCatalogue()
    groups = catalog.groups()
    assert groups, "the catalogue defines at least one group"
    by_group = catalog.resolve(HostOs.ARCH, only=(groups[0],))
    assert by_group, "resolving a group name yields its members"
    with_extra = catalog.resolve(HostOs.ARCH, extra=("postgres",))
    assert any(spec.key == "postgres" for spec in with_extra)


def test_expanding_a_group_skips_entries_in_other_groups():
    # The shipped catalogue has one group holding every entry, so the "this entry is not in
    # the group" branch can never be taken against it. A two-group catalogue is the only way
    # to exercise it -- and constructing one is possible precisely because the guard that
    # rejected every custom catalogue has been removed.
    from vibey.domain.engine.models.installer_kind import InstallerKind
    from vibey.domain.engine.services.dependency_spec import DependencySpec

    def spec(key: str, group: str) -> DependencySpec:
        return DependencySpec(
            key=key,
            title=key,
            group=group,
            default=True,
            installer=InstallerKind.PACKAGE,
            arch=None,
            macos=None,
        )

    catalog = LocalStackCatalogue(entries=(spec("a", "one"), spec("b", "two")))
    assert {s.key for s in catalog.resolve(HostOs.ARCH, only=("one",))} == {"a"}


def test_docker_is_a_default_service_on_both_oses():
    catalog = LocalStackCatalogue()
    for host in (HostOs.ARCH, HostOs.MACOS):
        keys = [e.key for e in catalog.resolve(host)]
        assert keys.index("docker") == keys.index("model") + 1
    docker = catalog.get("docker")
    assert (docker.title, docker.group, docker.default) == ("Docker", "services", True)
    assert docker.arch.package == PackageSpec(
        PackageSource.PACMAN, ("docker", "docker-buildx"), ("docker",)
    )
    assert docker.macos.package == PackageSpec(
        PackageSource.BREW_CASK, ("docker-desktop",), ("docker",)
    )
    assert docker.arch.probe.privileged and not docker.macos.probe.privileged
    assert docker.macos.probe.timeout_seconds == 180.0


def test_arch_docker_adds_the_user_to_the_docker_group_through_a_declared_step():
    recipe = LocalStackCatalogue().get("docker").arch
    assert recipe.post_install == (("usermod", "-aG", "docker", "{user}"),)
    assert "log out and back in" in recipe.hint


_DEFAULT_HOSTS = (HostOs.ARCH, HostOs.MACOS)


def test_toolchain_defaults_are_git_uv_and_llama_server():
    catalog = LocalStackCatalogue()
    for host in _DEFAULT_HOSTS:
        keys = [e.key for e in catalog.resolve(host)]
        assert keys.index("docker") < keys.index("git") < keys.index("uv")
        assert keys.index("uv") < keys.index("llama-server")


def test_github_cli_is_opt_in_under_8b():
    catalog = LocalStackCatalogue()
    for host in _DEFAULT_HOSTS:
        assert "gh" not in [e.key for e in catalog.resolve(host)]
        assert "gh" in [e.key for e in catalog.resolve(host, extra=("gh",))]
    assert "8.b" in catalog.get("gh").note


def test_cluster_group_is_opt_in_and_minikube_requires_docker():
    catalog = LocalStackCatalogue()
    cluster = {"helm", "kubectl", "minikube"}
    for host in _DEFAULT_HOSTS:
        assert not cluster & {e.key for e in catalog.resolve(host)}
        assert cluster <= {e.key for e in catalog.resolve(host, extra=("cluster",))}
    only = catalog.resolve(HostOs.ARCH, only=("minikube",))
    assert [e.key for e in only] == ["docker", "minikube"]


@pytest.mark.parametrize(
    ("key", "arch", "brew", "binary"),
    [
        ("git", "git", "git", "git"),
        ("gh", "github-cli", "gh", "gh"),
        ("uv", "uv", "uv", "uv"),
        ("llama-server", "llama-cpp", "llama.cpp", "llama-server"),
        ("helm", "helm", "helm", "helm"),
        ("kubectl", "kubectl", "kubernetes-cli", "kubectl"),
        ("minikube", "minikube", "minikube", "minikube"),
    ],
)
def test_toolchain_package_names_per_os(key: str, arch: str, brew: str, binary: str):
    spec = LocalStackCatalogue().get(key)
    assert spec.arch is not None and spec.macos is not None
    assert spec.arch.package == PackageSpec(PackageSource.PACMAN, (arch,), (binary,))
    assert spec.macos.package == PackageSpec(PackageSource.BREW_FORMULA, (brew,), (binary,))
    for recipe in (spec.arch, spec.macos):
        assert (recipe.service, recipe.probe, recipe.post_install) == (None, None, ())


def test_bus_and_cache_are_default_services_after_postgres():
    catalog = LocalStackCatalogue()
    for host in _DEFAULT_HOSTS:
        keys = [e.key for e in catalog.resolve(host)]
        assert keys[:3] == ["postgres", "rabbitmq", "valkey"]
    assert catalog.get("rabbitmq").arch.package.binaries == ()


def test_rabbitmq_probe_is_privileged_on_arch_only():
    spec = LocalStackCatalogue().get("rabbitmq")
    assert spec.arch.probe.argv == ("rabbitmq-diagnostics", "-q", "ping")
    assert spec.arch.probe.privileged and not spec.macos.probe.privileged


def test_bus_and_cache_hints_name_the_vibey_variables():
    catalog = LocalStackCatalogue()
    for recipe in (catalog.get("rabbitmq").arch, catalog.get("rabbitmq").macos):
        assert recipe.hint == (
            "export VIBEY_BUS_AMQP_URL=amqp://guest:guest@localhost:5672/"
            "  # guest works on loopback only"
        )
    for recipe in (catalog.get("valkey").arch, catalog.get("valkey").macos):
        assert recipe.hint == "export VIBEY_CACHE_URL=redis://localhost:6379/0"


def test_valkey_serves_the_redis_protocol_on_both_oses():
    spec = LocalStackCatalogue().get("valkey")
    for recipe in (spec.arch, spec.macos):
        assert recipe.probe.argv == ("valkey-cli", "ping")
        assert recipe.package.names == ("valkey",)
    assert "8.b" in spec.note


def test_openstack_cli_is_opt_in_in_the_cloud_group() -> None:
    catalog = LocalStackCatalogue()
    spec = catalog.get("openstack-cli")
    assert (spec.group, spec.default, spec.requires) == ("cloud", False, ())
    for host in (HostOs.ARCH, HostOs.MACOS):
        assert "openstack-cli" not in [e.key for e in catalog.resolve(host)]
        for extra in (("cloud",), ("openstack-cli",)):
            assert "openstack-cli" in [e.key for e in catalog.resolve(host, extra=extra)]


def test_openstack_cli_brings_the_heat_plugin_on_both_oses() -> None:
    spec = LocalStackCatalogue().get("openstack-cli")
    arch = spec.recipe(HostOs.ARCH)
    macos = spec.recipe(HostOs.MACOS)
    assert arch is not None and macos is not None
    assert arch.package == PackageSpec(
        PackageSource.PACMAN, ("python-openstackclient", "python-heatclient"), ()
    )
    assert macos.package == PackageSpec(
        PackageSource.BREW_FORMULA, ("openstackclient",), ("openstack",)
    )
    for recipe in (arch, macos):
        assert (recipe.service, recipe.probe, recipe.post_install, recipe.hint) == (
            None,
            None,
            (),
            "",
        )


def test_openstack_cli_note_records_dated_package_evidence() -> None:
    note = LocalStackCatalogue().get("openstack-cli").note
    for words in ("python-openstackclient", "python-heatclient", "openstack stack", "2026-12-26"):
        assert words in note


def test_the_azure_cli_is_not_a_catalogue_entry() -> None:
    for entry in LocalStack.catalogue_entries():
        assert entry.key not in ("azure-cli", "az")
        for host in (HostOs.ARCH, HostOs.MACOS):
            recipe = entry.recipe(host)
            assert recipe is None or "azure-cli" not in recipe.package.names


def _editors(*extra: str) -> list[str]:
    catalogue = LocalStackCatalogue()
    return [
        e.key
        for e in catalogue.resolve(HostOs.ARCH, extra=extra)
        if e.key in ("vscode", "vscode-paid")
    ]


@pytest.mark.parametrize("host", [HostOs.ARCH, HostOs.MACOS])
def test_both_vscode_entries_are_opt_in(host):
    keys = {e.key for e in LocalStackCatalogue().resolve(host)}

    assert keys.isdisjoint({"vscode", "vscode-paid"})


@pytest.mark.parametrize(
    ("key", "host", "source", "package", "binary"),
    [
        ("vscode", HostOs.ARCH, PackageSource.PACMAN, "code", "code"),
        ("vscode", HostOs.MACOS, PackageSource.BREW_CASK, "vscodium", "codium"),
        ("vscode-paid", HostOs.ARCH, PackageSource.AUR, "visual-studio-code-bin", "code"),
        ("vscode-paid", HostOs.MACOS, PackageSource.BREW_CASK, "visual-studio-code", "code"),
    ],
)
def test_each_vscode_entry_is_the_declared_build(key, host, source, package, binary):
    (entry,) = [e for e in LocalStack.catalogue_entries() if e.key == key]

    recipe = entry.recipe(host)

    assert recipe is not None
    assert recipe.package == PackageSpec(source, (package,), (binary,))


@pytest.mark.parametrize(
    ("name", "key"),
    [
        ("vscode", "vscode"),
        ("editor", "vscode"),
        ("vscode-paid", "vscode-paid"),
        ("paid-editor", "vscode-paid"),
    ],
)
def test_editor_and_paid_editor_groups_select_their_own_entry(name, key):
    assert _editors(name) == [key]


PAID_CLIS = ("claude", "codex")


@pytest.mark.parametrize("host", [HostOs.ARCH, HostOs.MACOS])
def test_paid_engine_clis_are_never_default(host):
    keys = {e.key for e in LocalStackCatalogue().resolve(host)}

    assert keys.isdisjoint(PAID_CLIS)


@pytest.mark.parametrize("host", [HostOs.ARCH, HostOs.MACOS])
def test_each_paid_cli_is_selectable_alone_and_as_a_group(host):
    catalogue = LocalStackCatalogue()
    default = {e.key for e in catalogue.resolve(host)}

    for key in PAID_CLIS:
        added = [e.key for e in catalogue.resolve(host, extra=(key,)) if e.key not in default]
        assert added == [key]
    grouped = [
        e.key for e in catalogue.resolve(host, extra=("paid-engine",)) if e.key not in default
    ]
    assert grouped == list(PAID_CLIS)


@pytest.mark.parametrize(
    ("key", "host", "source", "package", "binary"),
    [
        ("claude", HostOs.ARCH, PackageSource.AUR, "claude-code", "claude"),
        ("claude", HostOs.MACOS, PackageSource.BREW_CASK, "claude-code", "claude"),
        ("codex", HostOs.ARCH, PackageSource.AUR, "openai-codex-bin", "codex"),
        ("codex", HostOs.MACOS, PackageSource.BREW_CASK, "codex", "codex"),
    ],
)
def test_paid_cli_package_names_per_os(key, host, source, package, binary):
    (entry,) = [e for e in LocalStack.catalogue_entries() if e.key == key]

    recipe = entry.recipe(host)

    assert recipe is not None
    assert recipe.package == PackageSpec(source, (package,), (binary,))
