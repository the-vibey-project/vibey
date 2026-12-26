# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Callable, Mapping, Sequence
from typing import Self

from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.services.engine import Engine
from vibey.domain.engine.services.engine_descriptor import EngineDescriptor
from vibey.infrastructure.engine.models.cluster_check import ClusterCheck
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.cluster_preflight import ClusterPreflight
from vibey.infrastructure.engine.services.interfaces.engine_auth_check_interface import (
    EngineAuthCheckInterface,
)


class EngineAuthCheck(EngineAuthCheckInterface):
    """Judges engine credentials against the engines the worker will actually use.

    Since ADR-0037 every runner ships in the image, so ``which`` finds all five
    paid engines in every pod, including a default chart install that runs
    ``--provider scripted`` with no keys at all. Presence on ``PATH`` therefore
    says nothing about intent, and judging every binary it finds made that
    default install -- the one CI deploys -- fail this check. Intent is what the
    worker was told: its ``--engines`` allow-list (chart value ``worker.engines``)
    and its ``--provider`` (``worker.provider``). Those engines must be on
    ``PATH`` and hold an API key, because subscription login is a TTY flow that
    does not exist in a cluster. With neither set, nothing is required and the
    verdict says what the worker's default pool can and cannot authenticate.
    """

    def __init__(
        self,
        *,
        which: Callable[[str], str | None],
        allow_list: frozenset[EngineId] | None = None,
        provider: str = "scripted",
        api_key_envs: Mapping[EngineId, tuple[str, ...]] = ClusterPreflight.ENGINE_API_KEY_ENVS,
        provider_engines: Mapping[str, EngineId | None] = ClusterPreflight.PROVIDER_ENGINES,
        descriptors: Mapping[
            EngineId, EngineDescriptor
        ] = ClaudeloopLocalDescriptors.by_engine_id(),
        default_pool: Sequence[EngineDescriptor] = ClaudeloopLocalDescriptors.DEFAULT_DESCRIPTORS,
    ) -> None:
        if provider not in provider_engines:
            accepted = ", ".join(repr(p) for p in provider_engines)
            raise ValueError(f"provider must be one of {accepted}, not {provider!r}")
        self._which = which
        self._allow_list = allow_list
        self._provider = provider
        self._api_key_envs = api_key_envs
        self._provider_engine = provider_engines[provider]
        self._descriptors = descriptors
        self._default_pool = tuple(default_pool)

    @classmethod
    def for_worker(
        cls,
        *,
        engines: str | None,
        provider: str | None,
        which: Callable[[str], str | None],
    ) -> Self:
        """Built from the worker's own flag values, spelled the way the worker takes them.

        ``engines`` is the comma-separated ``--engines`` value; empty or ``None``
        means no allow-list, exactly as the worker and the chart treat it.
        ``provider`` ``None`` is the worker's default, ``scripted``. Raises
        ``ValueError`` naming the offending value.
        """
        allow_list: frozenset[EngineId] | None = None
        if engines:
            allow_list = frozenset(
                EngineId(name)
                for name in Engine.expand_loop_keywords(e.strip() for e in engines.split(","))
            )
        return cls(which=which, allow_list=allow_list, provider=provider or "scripted")

    @staticmethod
    def _names(engines: Sequence[EngineId]) -> str:
        return ", ".join(sorted(e.value for e in engines))

    def _has_key(self, environ: Mapping[str, str], engine: EngineId) -> bool:
        return any(environ.get(var) for var in self._api_key_envs.get(engine, ()))

    def _on_path(self, descriptor: EngineDescriptor) -> bool:
        return self._which(descriptor.binary) is not None

    def check(self, environ: Mapping[str, str]) -> ClusterCheck:
        required = set(self._allow_list or ())
        if self._provider_engine is not None:
            required.add(self._provider_engine)
        if not required:
            return self._nothing_required(environ)

        judged = sorted(required)
        missing = [e for e in judged if not self._on_path(self._descriptors[e])]
        keyless = [e for e in judged if not self._api_key_envs.get(e)]
        unauthenticated = [
            e
            for e in judged
            if e not in missing and e not in keyless and not self._has_key(environ, e)
        ]
        problems: list[str] = []
        if missing:
            problems.append(f"required but not on PATH: {self._names(missing)}")
        if unauthenticated:
            problems.append(
                f"installed but unauthenticated: {self._names(unauthenticated)} "
                "-- subscription login does not exist in a cluster; mount API keys "
                "as a Secret (engineAuth.keys)"
            )
        if problems:
            return ClusterCheck("engine-auth", False, "; ".join(problems))
        detail = f"{len(judged)} engine(s) this worker uses: {self._names(judged)}"
        if keyless:
            detail += f" ({self._names(keyless)} takes no API key)"
        return ClusterCheck("engine-auth", True, f"{detail}; every API key present")

    def _nothing_required(self, environ: Mapping[str, str]) -> ClusterCheck:
        """No allow-list and a provider that drives no engine subprocess.

        The worker's pool is then every engine it ships, and one without a key
        simply never passes conformance, so it is never selected. That is not a
        fault -- it is the scripted install -- but a pass that said nothing would
        hide the one fact an operator needs: whether BUILD can run at all.
        """
        shipped = [d.engine_id for d in self._default_pool if self._on_path(d)]
        keyed = [e for e in shipped if self._has_key(environ, e)]
        unkeyed = [e for e in shipped if e not in keyed]
        scope = f"no --engines allow-list and --provider {self._provider}: nothing required"
        if not keyed:
            return ClusterCheck(
                "engine-auth",
                True,
                f"{scope}. {len(shipped)} engine binaries on PATH, none with an API key, "
                "so no engine-driven (BUILD) job can run -- set worker.engines and "
                "engineAuth.keys to use one",
            )
        detail = f"{scope}. API key present: {self._names(keyed)}"
        if unkeyed:
            detail += f"; in the worker's default pool without one: {self._names(unkeyed)}"
        return ClusterCheck(
            "engine-auth",
            True,
            f"{detail}. Set worker.engines, and pass it here as --engines, to require them",
        )
