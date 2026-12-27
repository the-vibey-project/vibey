# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.media_provider_config import MediaProviderConfig
from vibey.domain.engine.services.config import Config
from vibey.domain.engine.services.interfaces.media_config_interface import MediaConfigInterface


@dataclass(frozen=True, slots=True)
class MediaConfig(MediaConfigInterface):
    """`[media]` (plan section 14.2): the visual stage's media generation.

    `generate` turns the per-asset generation jobs on (the visual stage is itself an
    opt-in the person made). Selection is `local_first`: a hosted provider is eligible
    only with `allow_external` (the explicit external-media consent) **and** a human's
    `declared_paid` on that provider whenever it costs anything, and every dollar it
    spends is counted against the cycle's cap.
    """

    mode: str = "local_first"
    generate: bool = True
    allow_external: bool = False
    max_cost_per_unit: float | None = None
    poll_seconds: int = Config.DEFAULT_MEDIA_POLL_SECONDS
    providers: Mapping[str, MediaProviderConfig] = field(default_factory=dict)
    builtin_weight: int = 1

    def weight_of(self, provider_id: str) -> int:
        """The declared weight of a provider; zero for one nobody declared."""
        if provider_id == Config.BUILTIN_MEDIA_PROVIDER:
            return self.builtin_weight
        declared = self.providers.get(provider_id)
        return 0 if declared is None else declared.weight

    @classmethod
    def from_data(cls, data: Mapping[str, Any]) -> "MediaConfig":
        raw = data.get("media")
        if raw is None:
            return cls()
        if not isinstance(raw, Mapping):
            raise ConfigError("media", "must be a table")
        table = dict(raw)
        unknown = sorted(set(table) - set(Config.MEDIA_KEYS))
        if unknown:
            raise ConfigError(f"media.{unknown[0]}", "is not a [media] key")
        mode = Config._optional(table, "mode", "media.mode", str, "local_first")
        if mode not in Config.MEDIA_MODES:
            raise ConfigError("media.mode", f"must be one of {Config.MEDIA_MODES}")
        ceiling = table.get("max_cost_per_unit")
        if ceiling is not None and (
            isinstance(ceiling, bool) or not isinstance(ceiling, int | float) or ceiling < 0
        ):
            raise ConfigError("media.max_cost_per_unit", "must be a non-negative number")
        poll = table.get("poll_seconds", Config.DEFAULT_MEDIA_POLL_SECONDS)
        if type(poll) is not int or poll < 1:
            raise ConfigError("media.poll_seconds", "must be an integer of at least 1")
        providers = Config._optional(table, "providers", "media.providers", dict, {})
        parsed: dict[str, MediaProviderConfig] = {}
        builtin_weight = 1
        for provider_id, body in providers.items():
            if not isinstance(provider_id, str) or not Config._MEDIA_PROVIDER_ID.fullmatch(
                provider_id
            ):
                raise ConfigError("media.providers", f"{provider_id!r} is not a provider id")
            path = f"media.providers.{provider_id}"
            if not isinstance(body, dict):
                raise ConfigError(path, "must be a table")
            if provider_id == Config.BUILTIN_MEDIA_PROVIDER:
                extra = sorted(set(body) - {"weight"})
                if extra:
                    raise ConfigError(
                        f"{path}.{extra[0]}",
                        "the built-in placeholder provider takes only a weight",
                    )
                builtin_weight = cls._weight(body, path)
                continue
            parsed[provider_id] = cls._provider(provider_id, body, path)
        return cls(
            mode=mode,
            generate=Config._optional(table, "generate", "media.generate", bool, True),
            allow_external=Config._optional(
                table, "allow_external", "media.allow_external", bool, False
            ),
            max_cost_per_unit=None if ceiling is None else float(ceiling),
            poll_seconds=poll,
            providers=parsed,
            builtin_weight=builtin_weight,
        )

    @staticmethod
    def _weight(body: dict[str, Any], path: str) -> int:
        weight = body.get("weight", 1)
        if type(weight) is not int or weight < 0:
            raise ConfigError(f"{path}.weight", "must be a non-negative integer")
        return weight

    @classmethod
    def _provider(cls, provider_id: str, body: dict[str, Any], path: str) -> MediaProviderConfig:
        unknown = sorted(set(body) - set(Config.MEDIA_PROVIDER_KEYS))
        if unknown:
            raise ConfigError(f"{path}.{unknown[0]}", "is not a media provider key")
        url = body.get("url")
        if not isinstance(url, str) or not url.startswith(("http://", "https://")):
            raise ConfigError(f"{path}.url", "must be an http:// or https:// URL")
        external = Config._optional(body, "external", path, bool, False)
        if external and not url.startswith("https://"):
            raise ConfigError(f"{path}.url", "a hosted (external) provider must use https")
        cost = body.get("cost_per_unit", 0.0)
        if isinstance(cost, bool) or not isinstance(cost, int | float) or cost < 0:
            raise ConfigError(path, "'cost_per_unit' must be a non-negative number")
        declared_paid = Config._optional(body, "declared_paid", path, bool, False)
        if cost > 0 and not declared_paid:
            raise ConfigError(
                path,
                "a provider with a cost_per_unit needs declared_paid = true (sub-doctrine 8.b)",
            )
        if declared_paid and cost == 0:
            raise ConfigError(path, "declared_paid needs a cost_per_unit above zero to declare")
        token_env = body.get("token_env")
        if token_env is not None:
            if not isinstance(token_env, str) or not Config._ENV_NAME.fullmatch(token_env):
                raise ConfigError(path, "'token_env' must be an environment variable name")
            expected = Config._media_token_variable(provider_id)
            if token_env != expected:
                # A repository file must not be able to name an arbitrary variable of the
                # operator's environment and have it sent to a host it also names: the
                # operator opts in per provider by setting exactly this one.
                raise ConfigError(path, f"'token_env' must be {expected!r} for this provider")
            if urlsplit(url).username is not None or urlsplit(url).password is not None:
                raise ConfigError(
                    path, "'token_env' cannot be combined with credentials in the url"
                )
            if not (urlsplit(url).scheme == "https" or Config._is_loopback_url(url)):
                raise ConfigError(
                    path, "'token_env' is only sent over https, or to a loopback address"
                )
        reference = body.get("reference_input_limit", 0)
        if type(reference) is not int or reference < 0:
            raise ConfigError(path, "'reference_input_limit' must be a non-negative integer")
        return MediaProviderConfig(
            provider_id=provider_id,
            url=url.rstrip("/"),
            weight=cls._weight(body, path),
            modalities=cls._names(
                body, "modalities", path, ("image",), Config.MEDIA_MODALITY_NAMES
            ),
            output_formats=cls._names(body, "output_formats", path, ("png",), None),
            external=external,
            declared_paid=declared_paid,
            cost_per_unit=float(cost),
            region=Config._optional(body, "region", f"{path}.region", str, "local"),
            retention_policy=Config._optional(
                body, "retention_policy", f"{path}.retention_policy", str, "unspecified"
            ),
            safety_policy=Config._optional(
                body, "safety_policy", f"{path}.safety_policy", str, "default"
            ),
            long_running=Config._optional(body, "long_running", path, bool, True),
            reference_input_limit=reference,
            token_env=token_env,
        )

    @staticmethod
    def _names(
        body: dict[str, Any],
        key: str,
        path: str,
        default: tuple[str, ...],
        allowed: tuple[str, ...] | None,
    ) -> tuple[str, ...]:
        value = body.get(key, list(default))
        if (
            not isinstance(value, list)
            or not value
            or not all(isinstance(item, str) and item for item in value)
            or (allowed is not None and not set(value) <= set(allowed))
        ):
            expected = f" from {allowed}" if allowed else ""
            raise ConfigError(path, f"{key!r} must be a non-empty list of names{expected}")
        return tuple(value)
