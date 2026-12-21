# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.claudeloop.models.backend_profile_error import BackendProfileError
from vibey.domain.claudeloop.models.backend_support import BackendSupport
from vibey.domain.claudeloop.services.backend_identity import BackendIdentity
from vibey.domain.claudeloop.services.backend_runtime import BackendRuntime
from vibey.domain.claudeloop.services.interfaces.backend_profile_interface import (
    BackendProfileInterface,
)


@dataclass(frozen=True, slots=True)
class BackendProfile(BackendProfileInterface):
    """One ``[profiles.<name>]`` table. Validated on construction, so an invalid
    profile can never reach the gateway. ``None`` on the tri-state fields means
    "derive from whether the profile is local"."""

    name: str = BackendSupport.DEFAULT_PROFILE_NAME
    base_url: str = ""
    auth_token: str = BackendSupport.DEFAULT_LOCAL_AUTH_TOKEN
    auth_token_env: str = ""
    model_low: str = ""
    model_medium: str = ""
    model_high: str = ""
    small_fast_model: str = ""
    subagent_model: str = ""
    context_window: int = 0
    max_output_tokens: int = 0
    cost_mode: BackendSupport.CostMode | None = None
    pass_effort: bool | None = None
    disable_nonessential_traffic: bool | None = None
    done_marker_fallback: bool | None = None
    cli_path: str = ""
    extra_env: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise BackendProfileError("a backend profile needs a non-empty name")
        base = self.base_url.strip()
        if base and not base.startswith(("http://", "https://")):
            raise BackendProfileError(
                f"[profiles.{self.name}] base_url must be an http:// or https:// URL, "
                f"got {self.base_url!r}"
            )
        for label, value in (
            ("context_window", self.context_window),
            ("max_output_tokens", self.max_output_tokens),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise BackendProfileError(
                    f"[profiles.{self.name}] {label} must be a non-negative integer "
                    f"(0 leaves Claude Code's own default), got {value!r}"
                )
        if self.cost_mode is not None and self.cost_mode not in BackendSupport.COST_MODES:
            raise BackendProfileError(
                f"[profiles.{self.name}] cost_mode must be one of {BackendSupport.COST_MODES}, "
                f"got {self.cost_mode!r}"
            )
        if self.auth_token_env and not BackendSupport._ENV_NAME.match(self.auth_token_env):
            raise BackendProfileError(
                f"[profiles.{self.name}] auth_token_env must name an environment "
                f"variable, got {self.auth_token_env!r}"
            )
        for key, _value in self.extra_env:
            if not BackendSupport._ENV_NAME.match(key):
                raise BackendProfileError(
                    f"[profiles.{self.name}] extra_env key {key!r} is not an "
                    "environment variable name"
                )
            if key in BackendSupport.PROFILE_OWNED_ENV_KEYS:
                raise BackendProfileError(
                    f"[profiles.{self.name}] extra_env may not set {key}; use base_url, "
                    "auth_token or auth_token_env, which keep a paid key off a local "
                    "backend"
                )
        if self.is_local:
            self._validate_local()
        else:
            self._validate_anthropic()

    def _validate_local(self) -> None:
        missing = [
            tier for tier in BackendSupport._MODEL_TIERS if not str(getattr(self, tier)).strip()
        ]
        if missing:
            raise BackendProfileError(
                f"[profiles.{self.name}] talks to {self.base_url} and must name every "
                f"model tier; missing {', '.join(missing)}. The claude-* defaults do not "
                "exist on a local backend."
            )
        for label in BackendSupport._LOCAL_MODEL_FIELDS:
            self._refuse_anthropic_id(label, str(getattr(self, label)))

    def _validate_anthropic(self) -> None:
        if self.auth_token_env:
            raise BackendProfileError(
                f"[profiles.{self.name}] auth_token_env only applies to a profile with "
                "base_url; the Anthropic backend authenticates through Claude Code"
            )
        if self.cost_mode == "zero":
            raise BackendProfileError(
                f'[profiles.{self.name}] cost_mode = "zero" would hide real Anthropic '
                "spend from every budget; only a profile with base_url may use it"
            )

    def _refuse_anthropic_id(self, label: str, model: str) -> None:
        if model.strip().lower().startswith(BackendSupport._ANTHROPIC_MODEL_PREFIX):
            raise BackendProfileError(
                f"profile {self.name!r} talks to {self.base_url}, which does not serve "
                f"the Anthropic model {model.strip()!r} ({label}); name a model that "
                "backend actually has"
            )

    @property
    def is_local(self) -> bool:
        return bool(self.base_url.strip())

    @property
    def effective_cost_mode(self) -> BackendSupport.CostMode:
        if self.cost_mode is not None:
            return self.cost_mode
        return "zero" if self.is_local else "reported"

    @property
    def effective_pass_effort(self) -> bool:
        return (not self.is_local) if self.pass_effort is None else self.pass_effort

    @property
    def effective_disable_nonessential_traffic(self) -> bool:
        if self.disable_nonessential_traffic is None:
            return self.is_local
        return self.disable_nonessential_traffic

    @property
    def effective_done_marker_fallback(self) -> bool:
        """Off on a local backend: only a structured verdict — itself a tool call —
        may complete the run, so a model that cannot call tools cannot claim Done."""
        if self.done_marker_fallback is None:
            return not self.is_local
        return self.done_marker_fallback

    @property
    def effective_small_fast_model(self) -> str:
        """Claude Code's background model. On a local backend it defaults to the
        ``low`` tier, because Claude Code's own default is a claude-haiku id the
        backend does not have."""
        if self.small_fast_model.strip():
            return self.small_fast_model.strip()
        return self.model_low.strip() if self.is_local else ""

    def tier_models(self, *, low: str, medium: str, high: str) -> tuple[str, str, str]:
        """The low/medium/high model ids this profile resolves to, falling back to
        the given top-level ids for any tier the profile leaves blank."""
        return (
            self.model_low.strip() or low,
            self.model_medium.strip() or medium,
            self.model_high.strip() or high,
        )

    def required_models(self) -> tuple[str, ...]:
        """Every model id this profile will ask its backend for, deduplicated in
        tier order — what `doctor` checks is actually present."""
        ordered: list[str] = []
        for candidate in (
            self.model_low,
            self.model_medium,
            self.model_high,
            self.effective_small_fast_model,
            self.subagent_model,
        ):
            model = candidate.strip()
            if model and model not in ordered:
                ordered.append(model)
        return tuple(ordered)

    def check_model(self, model: str) -> None:
        """Refuse a resolved run model (e.g. a raw ``--model`` id) the backend
        cannot serve."""
        if self.is_local:
            self._refuse_anthropic_id("model", model)

    def check_tools(self, *, web_search: bool, deep_research: bool) -> None:
        """Web search and deep research are Anthropic server-side tools; a local
        backend cannot execute them, so asking for them is refused up front rather
        than failing somewhere inside a turn."""
        if not self.is_local:
            return
        wanted = [
            flag
            for flag, enabled in (("web_search", web_search), ("deep_research", deep_research))
            if enabled
        ]
        if wanted:
            raise BackendProfileError(
                f"{' and '.join(wanted)} need Anthropic's server-side tools; profile "
                f"{self.name!r} talks to {self.base_url}, which cannot serve them"
            )

    def identity(self, *, ambient_base_url: str = "") -> BackendIdentity:
        if self.is_local:
            return BackendIdentity(kind="local", url=BackendIdentity.normalise_url(self.base_url))
        ambient = BackendIdentity.normalise_url(ambient_base_url)
        if ambient:
            return BackendIdentity(kind="gateway", url=ambient)
        return BackendIdentity()

    def env_overlay(self, *, auth_token: str) -> dict[str, str]:
        """The environment Claude Code is started with on top of the inherited one.

        The Anthropic profile adds nothing unless a key asks for it. A local profile
        points Claude Code at ``base_url``, blanks ``ANTHROPIC_API_KEY`` (an empty
        value overrides an inherited paid key; the SDK merges this dict last), and
        maps Claude Code's haiku/sonnet/opus aliases onto the profile's tiers so no
        ``claude-*`` id is ever sent to the backend. ``extra_env`` is applied last.
        """
        env: dict[str, str] = {}
        if self.is_local:
            env["ANTHROPIC_BASE_URL"] = self.base_url.strip()
            env["ANTHROPIC_AUTH_TOKEN"] = auth_token
            env["ANTHROPIC_API_KEY"] = ""
            env["ANTHROPIC_DEFAULT_SONNET_MODEL"] = self.model_low.strip()
            env["ANTHROPIC_DEFAULT_OPUS_MODEL"] = self.model_medium.strip()
        small_fast = self.effective_small_fast_model
        if small_fast:
            env["ANTHROPIC_DEFAULT_HAIKU_MODEL"] = small_fast
            env["ANTHROPIC_SMALL_FAST_MODEL"] = small_fast
        if self.subagent_model.strip():
            env["CLAUDE_CODE_SUBAGENT_MODEL"] = self.subagent_model.strip()
        if self.context_window > 0:
            env["CLAUDE_CODE_MAX_CONTEXT_TOKENS"] = str(self.context_window)
            env["CLAUDE_CODE_AUTO_COMPACT_WINDOW"] = str(self.context_window)
        if self.max_output_tokens > 0:
            env["CLAUDE_CODE_MAX_OUTPUT_TOKENS"] = str(self.max_output_tokens)
        if self.effective_disable_nonessential_traffic:
            env["CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"] = "1"
        env.update(dict(self.extra_env))
        return env

    def runtime(self, *, auth_token: str, subscription_first: bool = False) -> BackendRuntime:
        env = self.env_overlay(auth_token=auth_token)
        if subscription_first and not self.is_local:
            # The subscription is the default credential: an API key inherited from the shell would
            # make Claude Code bill API tokens instead. Blanked first, so the profile's own overlay wins.
            env = {**BackendSupport.SUBSCRIPTION_FIRST_BLANKS, **env}
        return BackendRuntime(
            env=tuple(env.items()),
            cli_path=self.cli_path.strip() or None,
            pass_effort=self.effective_pass_effort,
            cost_mode=self.effective_cost_mode,
            local=self.is_local,
            done_marker_fallback=self.effective_done_marker_fallback,
        )
