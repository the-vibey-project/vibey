# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Chooses the forge adapter a repository's `[platform]` table names (#138).

The one place a platform is named by kind. It maps each `ForgeKind` that has an adapter to
the code that builds one, and hands the result back as a `ForgeAdapterInterface`, so the
modules that ask about the forge stay forge-neutral.

The selector refuses any kind it has no adapter for, so a configuration that reached it by
some other road fails with the same sentence instead of getting an adapter for the wrong forge.
"""

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable, Mapping
from types import MappingProxyType
from urllib.parse import urlsplit

from vibey.infrastructure.gh.bitbucket_transport import BitbucketTransport
from vibey.infrastructure.gh.config import (
    ADAPTED_PLATFORM_KINDS,
    GhConfig,
    PlatformConfig,
    load_config,
)
from vibey.infrastructure.gh.forge import ForgeKind
from vibey.infrastructure.gh.forge_bitbucket import BitbucketForge
from vibey.infrastructure.gh.forge_forgejo import ForgejoForge
from vibey.infrastructure.gh.forge_github import GH_DEFAULT_HOST, GitHubForge
from vibey.infrastructure.gh.forge_gitlab import GitLabForge
from vibey.infrastructure.gh.forgejo_transport import ForgejoTransport
from vibey.infrastructure.gh.gh_transport import GhTransport
from vibey.infrastructure.gh.gitlab_transport import GitLabTransport
from vibey.infrastructure.gh.interfaces.forge_adapter_interface import ForgeAdapterInterface
from vibey.infrastructure.gh.interfaces.forge_selector_interface import ForgeSelectorInterface

# Builds one adapter from a repository's configuration. A callable rather than a class,
# so a test can register a double for a kind without subclassing anything.
AdapterFactory = Callable[[GhConfig], ForgeAdapterInterface]


class ForgeSelector(ForgeSelectorInterface):
    """Maps `[platform] kind` to the adapter that speaks to that forge."""

    def __init__(self, adapters: Mapping[ForgeKind, AdapterFactory] | None = None) -> None:
        self._adapters: Mapping[ForgeKind, AdapterFactory] = MappingProxyType(
            dict(adapters)
            if adapters is not None
            else {
                ForgeKind.GITHUB: self._github,
                **{
                    ForgeKind(kind): factory
                    for kind, factory in (
                        (ForgeKind.GITLAB.value, self._gitlab),
                        (ForgeKind.FORGEJO.value, self._forgejo),
                        (ForgeKind.BITBUCKET.value, self._bitbucket),
                    )
                    if kind in ADAPTED_PLATFORM_KINDS
                },
            }
        )

    @property
    def kinds(self) -> frozenset[ForgeKind]:
        """The kinds this selector can build an adapter for."""
        return frozenset(self._adapters)

    def select(self, cfg: GhConfig) -> ForgeAdapterInterface:
        factory = self._adapters.get(ForgeKind(cfg.platform.kind))
        if factory is None:
            raise ValueError(PlatformConfig.not_adapted(cfg.platform.kind))
        return factory(cfg)

    def current(self) -> ForgeAdapterInterface:
        return self.select(load_config())

    def resolve(
        self, forge: ForgeAdapterInterface | None, cfg: GhConfig | None = None
    ) -> ForgeAdapterInterface:
        if forge is not None:
            return forge
        if cfg is not None:
            return self.select(cfg)
        return self.current()

    @staticmethod
    def _github(cfg: GhConfig) -> ForgeAdapterInterface:
        host = cfg.platform.host
        transport = GhTransport(host=None if not host or host == GH_DEFAULT_HOST else host)
        return GitHubForge(
            root=cfg.root,
            repository=cfg.platform.repository,
            transport=transport,
        )

    @staticmethod
    def _gitlab(cfg: GhConfig) -> ForgeAdapterInterface:
        host = cfg.platform.host or GitLabTransport().host
        transport = GitLabTransport(
            host=host,
            token=os.environ.get(cfg.platform.token_env, "") if cfg.platform.token_env else "",
        )
        return GitLabForge(
            root=cfg.root,
            repository=_repository(cfg),
            transport=transport,
            host=host,
        )

    @staticmethod
    def _forgejo(cfg: GhConfig) -> ForgeAdapterInterface:
        host = cfg.platform.host or ForgejoTransport().host
        transport = ForgejoTransport(
            host=host,
            token=os.environ.get(cfg.platform.token_env, "") if cfg.platform.token_env else "",
        )
        return ForgejoForge(
            root=cfg.root,
            repository=_repository(cfg),
            transport=transport,
            host=host,
        )

    @staticmethod
    def _bitbucket(cfg: GhConfig) -> ForgeAdapterInterface:
        host = cfg.platform.host or BitbucketTransport().host
        transport = BitbucketTransport(
            host=host,
            token=os.environ.get(cfg.platform.token_env, "") if cfg.platform.token_env else "",
        )
        return BitbucketForge(root=cfg.root, repository=_repository(cfg), transport=transport)


def _repository(cfg: GhConfig) -> str:
    """Bind an adapter to configured repository identity or the local origin URL."""
    if cfg.platform.repository:
        return cfg.platform.repository
    result = subprocess.run(
        ["git", "config", "--get", "remote.origin.url"],
        cwd=cfg.root,
        capture_output=True,
        text=True,
        check=False,
    )
    remote = result.stdout.strip().removesuffix(".git")
    if not remote:
        return ""
    path = urlsplit(remote).path if "://" in remote else remote.rsplit(":", 1)[-1]
    return path.strip("/")
