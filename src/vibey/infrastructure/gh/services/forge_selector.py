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
from dataclasses import replace
from pathlib import Path
from types import MappingProxyType
from typing import cast
from urllib.parse import urlsplit

from vibey.infrastructure.gh.models.forge_kind import ForgeKind
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.bitbucket_forge import BitbucketForge
from vibey.infrastructure.gh.services.bitbucket_transport import BitbucketTransport
from vibey.infrastructure.gh.services.forge_adapter_reader import ForgeAdapterReader
from vibey.infrastructure.gh.services.forgejo_branch_rules import ForgejoBranchRules
from vibey.infrastructure.gh.services.forgejo_forge import ForgejoForge
from vibey.infrastructure.gh.services.forgejo_transport import ForgejoTransport
from vibey.infrastructure.gh.services.gh_transport import GhTransport
from vibey.infrastructure.gh.services.git_hub_discussions import GitHubDiscussions
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.git_hub_pipeline_steps import GitHubPipelineSteps
from vibey.infrastructure.gh.services.git_hub_pipelines import GitHubPipelines
from vibey.infrastructure.gh.services.git_lab_forge import GitLabForge
from vibey.infrastructure.gh.services.git_lab_transport import GitLabTransport
from vibey.infrastructure.gh.services.github_forge_reader import GithubForgeReader
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
    ForgeAdapterInterface,
)
from vibey.infrastructure.gh.services.interfaces.forge_reader_interface import ForgeReaderInterface
from vibey.infrastructure.gh.services.interfaces.forge_selector_interface import (
    ForgeSelectorInterface,
)
from vibey.infrastructure.gh.services.interfaces.gh_retry_interface import GhRetryInterface
from vibey.infrastructure.gh.services.interfaces.git_hub_discussions_interface import (
    GitHubDiscussionsInterface,
)
from vibey.infrastructure.gh.services.interfaces.git_hub_pipeline_steps_interface import (
    GitHubPipelineStepsInterface,
)
from vibey.infrastructure.gh.services.interfaces.git_hub_pipelines_interface import (
    GitHubPipelinesInterface,
)
from vibey.infrastructure.gh.services.not_supported import NotSupported
from vibey.infrastructure.gh.services.platform_config import PlatformConfig


class ForgeSelector(ForgeSelectorInterface):
    """Maps `[platform] kind` to the adapter that speaks to that forge."""

    AdapterFactory = Callable[[GhConfig], ForgeAdapterInterface]

    def __init__(
        self, adapters: Mapping[ForgeKind, ForgeSelector.AdapterFactory] | None = None
    ) -> None:
        self._adapters: Mapping[ForgeKind, ForgeSelector.AdapterFactory] = MappingProxyType(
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
                    if kind in InfrastructureGhConfig.ADAPTED_PLATFORM_KINDS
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
        return self.select(InfrastructureGhConfig.load_config())

    def resolve(
        self, forge: ForgeAdapterInterface | None, cfg: GhConfig | None = None
    ) -> ForgeAdapterInterface:
        if forge is not None:
            return forge
        if cfg is not None:
            return self.select(cfg)
        return self.current()

    def automation(
        self, cfg: GhConfig | None = None, *, retry: GhRetryInterface | None = None
    ) -> ForgeAdapterInterface:
        cfg = cfg if cfg is not None else InfrastructureGhConfig.load_config()
        adapter = self.select(replace(cfg, platform=self._automation_platform(cfg)))
        if retry is not None and isinstance(adapter, GitHubForge):
            transport = replace(cast(GhTransport, adapter.transport), retry=retry)
            return replace(adapter, transport=transport)
        return adapter

    def pipelines(
        self, cfg: GhConfig | None = None, *, repository: str | None = None
    ) -> GitHubPipelinesInterface:
        cfg = cfg if cfg is not None else InfrastructureGhConfig.load_config()
        adapter = self.automation(cfg)
        if not isinstance(adapter, GitHubForge):
            kind = ForgeKind(self._automation_platform(cfg).kind)
            raise ValueError(  # noqa: TRY004 - a configuration this command cannot serve
                NotSupported(kind, "reading workflow runs", "GitHub Actions only").problem
            )
        if repository is None:
            repository, problem = adapter.repository_name()
            if problem:
                raise RuntimeError(problem)
        return GitHubPipelines(adapter.transport, repository, adapter.root)

    def pipeline_steps(
        self,
        cfg: GhConfig | None = None,
        *,
        repository: str = "",
        retry: GhRetryInterface | None = None,
    ) -> GitHubPipelineStepsInterface:
        cfg = cfg if cfg is not None else InfrastructureGhConfig.load_config()
        adapter = self.automation(cfg, retry=retry)
        if not isinstance(adapter, GitHubForge):
            kind = ForgeKind(self._automation_platform(cfg).kind)
            raise ValueError(  # noqa: TRY004 - a configuration this command cannot serve
                NotSupported(kind, "this pipeline verb", "only GitHub answers it yet").problem
            )
        if not repository:
            repository, problem = adapter.repository_name()
            if problem:
                raise RuntimeError(problem)
        return GitHubPipelineSteps(adapter.transport, repository, adapter.root)

    @staticmethod
    def _automation_platform(cfg: GhConfig) -> PlatformConfig:
        """`cfg.platform` when the file declared a forge (or a caller built one naming a
        forge other than the default), else GitHub."""
        platform = cfg.platform
        if platform.declared or platform.kind != PlatformConfig.kind:
            return platform
        return replace(platform, kind=ForgeKind.GITHUB.value)

    def discussions(
        self, cfg: GhConfig | None = None, *, repository: str | None = None
    ) -> GitHubDiscussionsInterface:
        """GitHub Discussions for `repository`, else the configured one. No other forge
        this automation speaks to has discussions, so any other is refused."""
        cfg = cfg if cfg is not None else InfrastructureGhConfig.load_config()
        adapter = self.automation(cfg)
        if not isinstance(adapter, GitHubForge):
            kind = ForgeKind(self._automation_platform(cfg).kind)
            raise ValueError(  # noqa: TRY004 - a configuration this command cannot serve
                NotSupported(kind, "discussions", "GitHub Discussions only").problem
            )
        if repository is None:
            repository, problem = adapter.repository_name()
            if problem:
                raise RuntimeError(problem)
        return GitHubDiscussions(adapter.transport, repository, Path(adapter.root))

    def snapshot_reader(
        self, cfg: GhConfig, *, forge: str, repository: str, per_page: int
    ) -> ForgeReaderInterface:
        """The snapshot reader for `forge`: GitHub's own, or one over that forge's adapter.

        The platform table is used only when it names the same forge; another forge starts from
        that forge's own defaults, so a GitHub host in the file is never handed to a Forgejo
        reader, nor the other way round.
        """
        platform = self._platform_for(cfg, forge)
        adapter = self.select(replace(cfg, platform=replace(platform, repository=repository)))
        if isinstance(adapter, GitHubForge):
            return GithubForgeReader(adapter.transport, repository, per_page=per_page)
        return ForgeAdapterReader(
            forge=forge, repository=repository, adapter=adapter, per_page=per_page
        )

    def repository_for(self, cfg: GhConfig, forge: str) -> tuple[str, str]:
        """The repository `forge-snapshot` reads when `--repo` names none, and a problem.

        GitHub is asked for its own; another forge must be told, in `[platform] repository`.
        """
        if forge != ForgeKind.GITHUB.value:
            return cfg.platform.repository, ""
        return self.select(replace(cfg, platform=self._platform_for(cfg, forge))).repository_name()

    @staticmethod
    def _platform_for(cfg: GhConfig, forge: str) -> PlatformConfig:
        return cfg.platform if cfg.platform.kind == forge else PlatformConfig(kind=forge)

    @staticmethod
    def _github(cfg: GhConfig) -> ForgeAdapterInterface:
        host = cfg.platform.host
        transport = GhTransport(
            host=None if not host or host == GitHubForge.GH_DEFAULT_HOST else host
        )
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
            repository=ForgeSelector._repository(cfg),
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
            repository=ForgeSelector._repository(cfg),
            transport=transport,
            host=host,
            rules=ForgejoBranchRules(cfg.rulesets.forgejo),
        )

    @staticmethod
    def _bitbucket(cfg: GhConfig) -> ForgeAdapterInterface:
        host = cfg.platform.host or BitbucketTransport().host
        transport = BitbucketTransport(
            host=host,
            token=os.environ.get(cfg.platform.token_env, "") if cfg.platform.token_env else "",
        )
        return BitbucketForge(
            root=cfg.root, repository=ForgeSelector._repository(cfg), transport=transport
        )

    @staticmethod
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
