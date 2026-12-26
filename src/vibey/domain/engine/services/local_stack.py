# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import Any, Final

from vibey.domain.engine.models.host_recipe import HostRecipe
from vibey.domain.engine.models.installer_kind import InstallerKind
from vibey.domain.engine.models.package_source import PackageSource
from vibey.domain.engine.models.package_spec import PackageSpec
from vibey.domain.engine.models.probe_spec import ProbeSpec
from vibey.domain.engine.models.service_manager import ServiceManager
from vibey.domain.engine.models.service_spec import ServiceSpec
from vibey.domain.engine.services.dependency_spec import DependencySpec
from vibey.domain.engine.services.interfaces.local_stack_interface import LocalStackInterface
from vibey.domain.engine.services.sovereign_model import SovereignModel


class LocalStack(LocalStackInterface):
    """Domain model for the local dependency configuration used by the installer.

    This module declares the pure data structures that represent packages, services,
    probes, recipes and the overall catalogue of installable services for an
    operating system.  All types are frozen dataclasses with ``slots`` for
    memory efficiency and to help type‑checkers.

    The catalogue is declared data: the core entries (PostgreSQL, Ollama, the local model), the bus
    (RabbitMQ) and the cache (Valkey), the
    container runtime vibey builds and gates in, the developer toolchain, and the opt-in
    GitHub CLI and cluster tools.

    The code is pure – it contains no I/O, no async, no reliance on external
    services, and follows the same constraints as the rest of ``vibey.domain.engine``.
    """

    DEFAULT_LOCAL_MODEL: Final = SovereignModel.sovereign_catalog().default().tag

    DEFAULT_LOCAL_MODEL_DOWNLOAD: Final = SovereignModel.sovereign_catalog().default().download

    _POSTGRES_HINT = "export VIBEY_PG_URL=postgresql://$USER@localhost:5432/vibey"

    _RABBITMQ_HINT = (
        "export VIBEY_BUS_AMQP_URL=amqp://guest:guest@localhost:5672/"
        "  # guest works on loopback only"
    )

    _VALKEY_HINT = "export VIBEY_CACHE_URL=redis://localhost:6379/0"

    @classmethod
    @functools.cache
    def _package_postgres_arch(cls) -> PackageSpec:
        return PackageSpec(PackageSource.PACMAN, ("postgresql",), ("pg_isready",))

    @classmethod
    @functools.cache
    def _package_postgres_macos(cls) -> PackageSpec:
        return PackageSpec(PackageSource.BREW_FORMULA, ("postgresql@17",), ())

    @classmethod
    @functools.cache
    def _package_postgres_fedora(cls) -> PackageSpec:
        return PackageSpec(PackageSource.DNF, ("postgresql-server",), ("postgresql-setup",))

    @classmethod
    @functools.cache
    def _postgres_arch_recipe(cls) -> HostRecipe:
        return HostRecipe(LocalStack._package_postgres_arch(), hint=LocalStack._POSTGRES_HINT)

    @classmethod
    @functools.cache
    def _postgres_fedora_recipe(cls) -> HostRecipe:
        return HostRecipe(LocalStack._package_postgres_fedora(), hint=LocalStack._POSTGRES_HINT)

    @classmethod
    @functools.cache
    def _postgres_macos_recipe(cls) -> HostRecipe:
        return HostRecipe(LocalStack._package_postgres_macos(), hint=LocalStack._POSTGRES_HINT)

    @staticmethod
    def _tool(
        key: str,
        title: str,
        group: str,
        arch: str,
        brew: str,
        binary: str,
        *,
        default: bool = True,
        note: str = "",
        requires: tuple[str, ...] = (),
    ) -> DependencySpec:
        """A tool that is only a package: no daemon, probe or post-install step."""
        return DependencySpec(
            key=key,
            title=title,
            group=group,
            default=default,
            installer=InstallerKind.PACKAGE,
            arch=HostRecipe(PackageSpec(PackageSource.PACMAN, (arch,), (binary,))),
            macos=HostRecipe(PackageSpec(PackageSource.BREW_FORMULA, (brew,), (binary,))),
            note=note,
            requires=requires,
        )

    @classmethod
    @functools.cache
    def _catalogue_entries(cls) -> tuple[DependencySpec, ...]:
        return (
            DependencySpec(
                key="postgres",
                title="PostgreSQL",
                group="services",
                default=True,
                installer=InstallerKind.POSTGRES,
                arch=LocalStack._postgres_arch_recipe(),
                fedora=LocalStack._postgres_fedora_recipe(),
                macos=LocalStack._postgres_macos_recipe(),
                note="Homebrew is pinned to 17, the major the chart (deploy/helm/vibey/values.yaml:53) and CI run. Arch's repositories carry only the current major (18.6 on 2026-09-22), which vibey supports (14+). Fedora carries the release's default major, which vibey supports (14+).",
            ),
            DependencySpec(
                key="rabbitmq",
                title="RabbitMQ",
                group="services",
                default=True,
                installer=InstallerKind.PACKAGE,
                arch=HostRecipe(
                    PackageSpec(PackageSource.PACMAN, ("rabbitmq",)),
                    ServiceSpec(ServiceManager.SYSTEMD, "rabbitmq"),
                    # Privileged: Arch's RabbitMQ scripts run only as root or the rabbitmq user.
                    ProbeSpec(
                        ("rabbitmq-diagnostics", "-q", "ping"),
                        privileged=True,
                        timeout_seconds=120.0,
                    ),
                    hint=LocalStack._RABBITMQ_HINT,
                ),
                macos=HostRecipe(
                    PackageSpec(PackageSource.BREW_FORMULA, ("rabbitmq",)),
                    ServiceSpec(ServiceManager.BREW_SERVICES, "rabbitmq"),
                    ProbeSpec(("rabbitmq-diagnostics", "-q", "ping"), timeout_seconds=120.0),
                    hint=LocalStack._RABBITMQ_HINT,
                ),
                note="No binaries: Homebrew links RabbitMQ's scripts into sbin, so the package "
                "query is the test for installed.",
            ),
            DependencySpec(
                key="valkey",
                title="Valkey (Redis protocol)",
                group="services",
                default=True,
                installer=InstallerKind.PACKAGE,
                arch=HostRecipe(
                    PackageSpec(PackageSource.PACMAN, ("valkey",), ("valkey-server",)),
                    ServiceSpec(ServiceManager.SYSTEMD, "valkey"),
                    ProbeSpec(("valkey-cli", "ping"), timeout_seconds=60.0),
                    hint=LocalStack._VALKEY_HINT,
                ),
                macos=HostRecipe(
                    PackageSpec(PackageSource.BREW_FORMULA, ("valkey",), ("valkey-server",)),
                    ServiceSpec(ServiceManager.BREW_SERVICES, "valkey"),
                    ProbeSpec(("valkey-cli", "ping"), timeout_seconds=60.0),
                    hint=LocalStack._VALKEY_HINT,
                ),
                note="Valkey serves 8.b's Redis surface: BSD-3 (8.a), the only Redis-protocol "
                "server in Arch's official repositories; flip to `redis` here if the operator "
                "reads 8.b as the product.",
            ),
            DependencySpec(
                key="ollama",
                title="Ollama",
                group="services",
                default=True,
                installer=InstallerKind.PACKAGE,
                arch=HostRecipe(
                    PackageSpec(PackageSource.PACMAN, ("ollama",), ("ollama",)),
                    ServiceSpec(ServiceManager.SYSTEMD, "ollama"),
                    ProbeSpec(("ollama", "list"), timeout_seconds=60.0),
                ),
                fedora=HostRecipe(
                    PackageSpec(PackageSource.DNF, ("ollama",), ("ollama",)),
                    ServiceSpec(ServiceManager.SYSTEMD, "ollama"),
                    ProbeSpec(("ollama", "list"), timeout_seconds=60.0),
                ),
                macos=HostRecipe(
                    PackageSpec(PackageSource.BREW_FORMULA, ("ollama",), ("ollama",)),
                    ServiceSpec(ServiceManager.BREW_SERVICES, "ollama"),
                    ProbeSpec(("ollama", "list"), timeout_seconds=60.0),
                ),
            ),
            DependencySpec(
                key="model",
                title=f"local model {LocalStack.DEFAULT_LOCAL_MODEL}",
                group="services",
                default=True,
                installer=InstallerKind.MODEL,
                arch=HostRecipe(PackageSpec(PackageSource.NONE)),
                fedora=HostRecipe(PackageSpec(PackageSource.NONE)),
                macos=HostRecipe(PackageSpec(PackageSource.NONE)),
                requires=("ollama",),
            ),
            DependencySpec(
                key="docker",
                title="Docker",
                group="services",
                default=True,
                installer=InstallerKind.PACKAGE,
                arch=HostRecipe(
                    PackageSpec(PackageSource.PACMAN, ("docker", "docker-buildx"), ("docker",)),
                    ServiceSpec(ServiceManager.SYSTEMD, "docker"),
                    ProbeSpec(("docker", "info"), privileged=True, timeout_seconds=60.0),
                    post_install=(("usermod", "-aG", "docker", "{user}"),),
                    hint="log out and back in once so your user can reach Docker without sudo",
                ),
                macos=HostRecipe(
                    PackageSpec(PackageSource.BREW_CASK, ("docker-desktop",), ("docker",)),
                    ServiceSpec(ServiceManager.MACOS_APP, "Docker"),
                    ProbeSpec(
                        ("docker", "info"),
                        timeout_seconds=180.0,
                        timeout_hint="Docker Desktop opens a window on its first start: accept its "
                        "service agreement there, then re-run `vibey install --only docker`",
                    ),
                ),
                note="Arch: the pacman engine (Apache-2.0, official repositories) over the "
                "AUR-only, proprietary Docker Desktop for Linux (8.a). macOS: Docker Desktop, the "
                "operator's choice, 2026-09-22. No Fedora recipe yet: its unit name is unverified.",
            ),
            LocalStack._tool("git", "git", "toolchain", "git", "git", "git"),
            LocalStack._tool(
                "gh",
                "GitHub CLI",
                "toolchain",
                "github-cli",
                "gh",
                "gh",
                default=False,
                note="opt-in: GitHub is declared-only under 8.b; Forgejo is the forge default",
            ),
            LocalStack._tool("uv", "uv", "toolchain", "uv", "uv", "uv"),
            LocalStack._tool(
                "llama-server",
                "llama.cpp server",
                "toolchain",
                "llama-cpp",
                "llama.cpp",
                "llama-server",
            ),
            LocalStack._tool("helm", "Helm", "cluster", "helm", "helm", "helm", default=False),
            LocalStack._tool(
                "kubectl",
                "kubectl",
                "cluster",
                "kubectl",
                "kubernetes-cli",
                "kubectl",
                default=False,
            ),
            LocalStack._tool(
                "minikube",
                "minikube",
                "cluster",
                "minikube",
                "minikube",
                "minikube",
                default=False,
                requires=("docker",),
            ),
            DependencySpec(
                key="vscode",
                title="VS Code (Code - OSS)",
                group="editor",
                default=False,
                installer=InstallerKind.PACKAGE,
                arch=HostRecipe(PackageSpec(PackageSource.PACMAN, ("code",), ("code",))),
                macos=HostRecipe(PackageSpec(PackageSource.BREW_CASK, ("vscodium",), ("codium",))),
                note="opt-in. VS Code's open-source build, Code - OSS: the sovereign editor (8.b).",
            ),
            DependencySpec(
                key="vscode-paid",
                title="VS Code (Microsoft)",
                group="paid-editor",
                default=False,
                installer=InstallerKind.PACKAGE,
                arch=HostRecipe(
                    PackageSpec(PackageSource.AUR, ("visual-studio-code-bin",), ("code",))
                ),
                macos=HostRecipe(
                    PackageSpec(PackageSource.BREW_CASK, ("visual-studio-code",), ("code",))
                ),
                note="opt-in and declared: Microsoft's build, the default IDE for paid loops "
                "(8.b). On Arch it replaces Code - OSS.",
            ),
            DependencySpec(
                key="claude",
                title="Claude Code CLI",
                group="paid-engine",
                default=False,
                installer=InstallerKind.PACKAGE,
                arch=HostRecipe(PackageSpec(PackageSource.AUR, ("claude-code",), ("claude",))),
                macos=HostRecipe(
                    PackageSpec(PackageSource.BREW_CASK, ("claude-code",), ("claude",))
                ),
                note="opt-in: paid engines are declared-only (8.b); installing the CLI does "
                "not enable the engine",
            ),
            DependencySpec(
                key="codex",
                title="Codex CLI",
                group="paid-engine",
                default=False,
                installer=InstallerKind.PACKAGE,
                arch=HostRecipe(PackageSpec(PackageSource.AUR, ("openai-codex-bin",), ("codex",))),
                macos=HostRecipe(PackageSpec(PackageSource.BREW_CASK, ("codex",), ("codex",))),
                note="opt-in: paid engines are declared-only (8.b); installing the CLI does "
                "not enable the engine",
            ),
            DependencySpec(
                key="openstack-cli",
                title="OpenStack CLI with the Heat plugin",
                group="cloud",
                default=False,
                installer=InstallerKind.PACKAGE,
                arch=HostRecipe(
                    PackageSpec(
                        PackageSource.PACMAN, ("python-openstackclient", "python-heatclient"), ()
                    )
                ),
                macos=HostRecipe(
                    PackageSpec(PackageSource.BREW_FORMULA, ("openstackclient",), ("openstack",))
                ),
                note=(
                    "opt-in: `vibey worker --cloud cli` drives `openstack stack` for "
                    '[deploy].target = "openstack" (8.b), '
                    "and `openstack stack` needs the Heat plugin beside the base client. "
                    "Read 2026-12-26 (archlinux.org, formulae.brew.sh): "
                    "Arch extra/python-openstackclient 10.8.0-1 (ships /usr/bin/openstack) "
                    "and extra/python-heatclient 5.3.0-1, both official; "
                    "Homebrew formula openstackclient 10.8.0 bundles python-heatclient "
                    "and its test runs `openstack stack list`. "
                    "Arch declares no binary: an `openstack` on PATH does not prove "
                    "the Heat plugin is installed."
                ),
            ),
        )

    @classmethod
    @functools.cache
    def catalogue_entries(cls) -> Any:
        return LocalStack._catalogue_entries()
