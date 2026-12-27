# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AiConfig:
    """Where the AI steps send their requests, and which secret authorises them.

    Every AI step runs Claude Code, which honours `ANTHROPIC_BASE_URL`. Pointing that at a
    gateway serving the Anthropic Messages API — LiteLLM and friends translate it to
    Gemini, Qwen, a local model, anything — is the whole of what it takes to run this
    automation somewhere other than Anthropic. The alternative, teaching five workflows
    about a second vendor's request shape, buys nothing the gateway does not.

    Nothing here changes behaviour until `base_url` is set: empty means the default
    endpoint, exactly as before this existed.

    `auth_secret` names a repository secret rather than carrying a token, because a
    configuration file is committed and a token must never be. Both header conventions are
    populated from it when a gateway is in use — Claude Code sends `x-api-key`, while some
    gateways read `Authorization` — so one secret works either way.
    """

    base_url: str = ""
    auth_secret: str = "ANTHROPIC_API_KEY"
    # How `auth_secret` authorises the claude-code-action step: "api_key" (the default, the
    # `anthropic_api_key` input, billed per token) or "oauth" (the `claude_code_oauth_token`
    # input, a subscription token from `claude setup-token`; ADR-0107's subscription-first
    # default). A gateway authenticates with the secret as a bearer token, so it has no oauth.
    auth: str = "api_key"

    def __post_init__(self) -> None:
        from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

        if not InfrastructureGhConfig.SECRET_NAME_PATTERN.match(self.auth_secret):
            raise ValueError(f"ai.auth_secret is not a valid secret name: {self.auth_secret!r}")
        if self.auth not in ("api_key", "oauth"):
            raise ValueError(f"ai.auth must be 'api_key' or 'oauth', not {self.auth!r}")
        if self.auth == "oauth" and self.base_url:
            raise ValueError("ai.auth = 'oauth' cannot be combined with ai.base_url (a gateway)")
        if self.base_url:
            if not self.base_url.startswith(("http://", "https://")):
                raise ValueError(f"ai.base_url must be an http(s) URL: {self.base_url!r}")
            # It renders into a workflow as a YAML scalar; whitespace would either break
            # the document or smuggle a second key in beside it.
            if any(character.isspace() for character in self.base_url):
                raise ValueError("ai.base_url must contain no whitespace")
