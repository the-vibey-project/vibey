# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.searxng_provision import SearxngProvision
from vibey.infrastructure.engine.services.search import Search
from vibey.infrastructure.engine.services.searxng_files import SearxngFiles


@dataclass(frozen=True, slots=True)
class WebSearchSettings:
    """Where the local SearXNG is, whether there is a Brave backup, and how long and how much to
    ask for."""

    searxng_url: str = Search.DEFAULT_SEARXNG_URL
    brave_key: str | None = field(default=None, repr=False)
    timeout_seconds: float = Search.DEFAULT_TIMEOUT_SECONDS
    results: int = Search.DEFAULT_RESULTS
    brave_key_env: str | None = None
    """Which variable the Brave key came from: what may be said, never the key."""
    searxng_url_env: str | None = None
    """Which variable set the SearXNG URL; None when it is the default."""
    searxng_instance: str | None = None
    """The `instance_name` the SearXNG must answer with, when one is expected."""
    identity_ttl_seconds: float = Search.DEFAULT_IDENTITY_TTL_SECONDS
    provisioned: bool = False
    """The URL and marker came from the person's record of the SearXNG vibey installed."""

    @property
    def has_backup(self) -> bool:
        return self.brave_key is not None

    @classmethod
    def from_environment(
        cls,
        environ: Mapping[str, str],
        *,
        provisioned: Callable[[], SearxngProvision | None] | None = None,
    ) -> "WebSearchSettings":
        """The settings the environment declares. Never None: search is always the local
        SearXNG, at `VIBEY_SEARXNG_URL`, else at the port of the SearXNG vibey provisioned (its
        record in the person's configuration folder, read by `provisioned`, by default
        `SearxngFiles.personal().read`), else at the loopback default. The record is read only
        when neither `VIBEY_SEARXNG_URL` nor `VIBEY_SEARXNG_INSTANCE` is set; one that cannot be
        read, or holds a value vibey would not have written, is not used.

        The Brave key is `VIBEY_BRAVE_API_KEY`, else `WEBSEARCH_BRAVE_API_KEY`, else
        `BRAVE_SEARCH_API_KEY`, and is only ever a backup. `VIBEY_SEARCH_PROVIDER` may be unset
        or `searxng`; `brave`, or a value that cannot be read, is refused by name."""
        chosen = Search._setting(environ, Search.SEARCH_PROVIDER_ENV).lower()
        if chosen == "brave":
            raise ConfigError(
                Search.SEARCH_PROVIDER_ENV,
                "Brave is a backup only, never the primary: leave this unset (or searxng) and set"
                f" {Search.BRAVE_KEY_ENV} or {Search.BRAVE_KEY_ALIAS_ENV}; vibey then asks Brave only when the"
                " local SearXNG fails, and says so",
            )
        if chosen not in {"", "searxng"}:
            raise ConfigError(
                Search.SEARCH_PROVIDER_ENV, f"must be searxng (or unset), got {chosen!r}"
            )
        url_env = Search._setting_name(environ, Search.SEARXNG_URL_ENV)
        searxng = Search._setting(environ, Search.SEARXNG_URL_ENV) or Search.DEFAULT_SEARXNG_URL
        Search._check_http_url(searxng, Search.SEARXNG_URL_ENV)
        instance = Search._setting(environ, Search.SEARXNG_INSTANCE_ENV) or None
        provision = (
            Search._provisioned(provisioned or SearxngFiles.personal().read)
            if url_env is None and instance is None
            else None
        )
        if provision is not None:
            searxng, instance = f"http://127.0.0.1:{provision.port}", provision.marker
        # Exactly three names, first wins: vibey's own, its `WEBSEARCH_*` form, then Brave's.
        brave_env, brave = next(
            (
                (name, value)
                for name in Search.BRAVE_KEY_NAMES
                if (value := (environ.get(name) or "").strip())
            ),
            (None, None),
        )
        return cls(
            searxng_url=searxng,
            brave_key=brave,
            timeout_seconds=Search._positive_float(
                environ, Search.SEARCH_TIMEOUT_ENV, Search.DEFAULT_TIMEOUT_SECONDS
            ),
            results=Search._bounded_int(environ, Search.SEARCH_RESULTS_ENV, Search.DEFAULT_RESULTS),
            brave_key_env=brave_env,
            searxng_url_env=url_env,
            searxng_instance=instance,
            identity_ttl_seconds=Search._positive_float(
                environ, Search.SEARCH_IDENTITY_TTL_ENV, Search.DEFAULT_IDENTITY_TTL_SECONDS
            ),
            provisioned=provision is not None,
        )
