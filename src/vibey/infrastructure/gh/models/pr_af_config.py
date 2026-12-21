# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True)
class PrAfConfig:
    """Agent-Field `pr-af` as the repository's declared exact-head reviewer.

    pr-af is a third-party reviewer that runs as an AgentField node in Docker Compose and
    reaches a model through OpenRouter -- a paid counterparty, so sub-doctrine 8.b makes it
    declared-only and `enabled` is false for every adopter that says nothing. This
    repository declares it on (`.vibey-gh.toml`), with the sovereign lane still running
    beside it as the second opinion.

    The venue chooses the model, which is how cost and independence are balanced: a hosted
    runner cannot reach the operator's machine, so it reviews through OpenRouter, while the
    operator's own runner (`host_enabled`) may review on a model it serves itself
    (`host_provider = "local"`), which costs nothing. `hosted_enabled = false` drops the
    paid venue entirely, so a repository can run on its own hardware and never hold an
    OpenRouter key.

    `ref` is a full commit SHA, never a branch: the review job checks third-party code out
    with a token that can write the pull request. A branch would let that code change
    between runs without a diff in this repository. Updating the reviewer is therefore a
    commit here, reviewed like any other dependency bump.

    The job runs on a GitHub-hosted runner by default. `host_enabled` offers the operator's
    own runner instead -- but only while its heartbeat is fresh, so a sleeping laptop
    cannot queue a pull request forever -- and the hosted job runs whenever the host is not
    ready. The hosted job remains the default venue.
    """

    enabled: bool = False
    # Whether the gate follows pr-af's verdict instead of the sovereign/paid fallback. True
    # only matters while `enabled`; with no pr-af verdict the fallback decides either way.
    default: bool = True
    # `owner/name`, as `actions/checkout` spells a repository.
    repository: str = "Agent-Field/pr-af"
    # A full 40-character commit SHA. Empty until a repository declares one.
    ref: str = ""
    runs_on: str = "ubuntu-latest"
    # Prefer the operator's own runner when its heartbeat is fresh. Off by default: the
    # hosted venue needs no machine to be awake. The host venue is the sovereign lane's
    # runner -- its label and heartbeat are `[pr_automation.fallback]`'s -- so the readiness
    # probe is evidence about the machine the job will actually land on.
    host_enabled: bool = False
    model: str = "deepseek/deepseek-v4-flash-0731"
    # Whether the GitHub-hosted venue exists. True by default -- it is what makes the gate
    # dependable when the operator's machine sleeps. False drops the paid venue: with the
    # host not ready, pr-af gives no verdict and the fallback decides.
    hosted_enabled: bool = True
    # Which model the HOST venue reviews on: "openrouter" (the paid model above, the
    # default) or "local" (a model the operator serves, at no cost). The hosted venue is
    # always OpenRouter, because a hosted runner cannot reach the operator's machine.
    host_provider: str = "openrouter"
    # The local model id and server. Empty means the sovereign lane's own
    # (`[pr_automation.fallback]` model and base_url), so one declaration serves both.
    local_model: str = ""
    local_base_url: str = ""
    # Whether a local model's "nothing blocking" may pass the gate by itself. FALSE by
    # default, because a smaller model's approval is the unsafe direction: its block is
    # authoritative (fail closed), but a pass leaves the sovereign/paid fallback to decide,
    # exactly as if pr-af had produced no verdict. Turn it on once its reviews have earned it.
    local_verdict_passes: bool = False
    depth: str = "standard"
    # The review's own caps, passed to pr-af's input. A review that reaches either cap is
    # not a verdict: the gate falls back rather than treating a partial pass as a pass.
    max_cost_usd: float = 2.0
    max_duration_seconds: int = 3600
    # The workflow job's limit: build, review and teardown. A hosted job stops at 360.
    timeout_minutes: int = 120
    # The repository secret holding the OpenRouter key, named rather than carried.
    openrouter_secret: str = "OPENROUTER_API_KEY"

    _DEPTHS = ("auto", "quick", "standard", "deep")
    _HOST_PROVIDERS = ("openrouter", "local")

    @property
    def needs_openrouter(self) -> bool:
        """Whether any scheduled venue reads the router secret.

        A repository that reviews only on its own hardware, with a local model, never holds
        an OpenRouter key at all.
        """
        return self.hosted_enabled or (self.host_enabled and self.host_provider == "openrouter")

    def __post_init__(self) -> None:
        from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

        for key in ("enabled", "default", "host_enabled", "hosted_enabled", "local_verdict_passes"):
            value = getattr(self, key)
            if not isinstance(value, bool):
                raise ValueError(  # noqa: TRY004
                    f"pr_automation.pr_af.{key} must be true or false, not {value!r}"
                )
        if not self.enabled:
            return
        if self.host_provider not in self._HOST_PROVIDERS:
            raise ValueError(
                "pr_automation.pr_af.host_provider must be one of "
                f"{', '.join(self._HOST_PROVIDERS)}: {self.host_provider!r}"
            )
        if not (self.hosted_enabled or self.host_enabled):
            raise ValueError(
                "pr_automation.pr_af needs at least one venue: hosted_enabled or host_enabled"
            )
        if self.host_provider == "local" and not self.host_enabled:
            raise ValueError(
                'pr_automation.pr_af.host_provider = "local" needs host_enabled = true: a '
                "local model is served by the operator's own runner, never a hosted one"
            )
        if self.local_model and not InfrastructureGhConfig._PR_AF_MODEL_RE.fullmatch(
            self.local_model
        ):
            raise ValueError(
                f"pr_automation.pr_af.local_model is not a model id: {self.local_model!r}"
            )
        if self.local_base_url:
            parts = urlsplit(self.local_base_url)
            if parts.scheme not in ("http", "https") or not parts.hostname:
                raise ValueError(
                    "pr_automation.pr_af.local_base_url must be an http(s) address: "
                    f"{self.local_base_url!r}"
                )
        if not InfrastructureGhConfig._RUNNER_SLUG_RE.fullmatch(self.repository):
            raise ValueError(
                f"pr_automation.pr_af.repository must be an owner/name: {self.repository!r}"
            )
        if not InfrastructureGhConfig._PR_AF_COMMIT_RE.fullmatch(self.ref):
            raise ValueError(
                "pr_automation.pr_af.ref must be a full 40-character commit SHA, never a "
                f"branch: {self.ref!r}"
            )
        if not InfrastructureGhConfig._RUNNER_LABEL_RE.fullmatch(self.runs_on):
            raise ValueError(
                "pr_automation.pr_af.runs_on must be one GitHub-hosted runner label: "
                f"{self.runs_on!r}"
            )
        if not InfrastructureGhConfig._PR_AF_MODEL_RE.fullmatch(self.model):
            raise ValueError(f"pr_automation.pr_af.model is not a model id: {self.model!r}")
        if self.depth not in self._DEPTHS:
            raise ValueError(
                f"pr_automation.pr_af.depth must be one of {', '.join(self._DEPTHS)}: {self.depth!r}"
            )
        if not InfrastructureGhConfig._real(self.max_cost_usd) or not 0 < self.max_cost_usd <= 100:
            raise ValueError("pr_automation.pr_af.max_cost_usd must be above 0, at most 100")
        if (
            type(self.max_duration_seconds) is not int
            or not 60 <= self.max_duration_seconds <= 21600
        ):
            raise ValueError(
                "pr_automation.pr_af.max_duration_seconds must be a whole number from 60 to 21600"
            )
        if type(self.timeout_minutes) is not int or not 10 <= self.timeout_minutes <= 350:
            raise ValueError(
                "pr_automation.pr_af.timeout_minutes must be a whole number from 10 to 350"
            )
        if self.max_duration_seconds + 900 > self.timeout_minutes * 60:
            raise ValueError(
                "pr_automation.pr_af.timeout_minutes must leave at least 15 minutes beyond "
                "max_duration_seconds for the compose build, startup and teardown"
            )
        if not InfrastructureGhConfig.SECRET_NAME_PATTERN.fullmatch(self.openrouter_secret):
            raise ValueError(
                "pr_automation.pr_af.openrouter_secret must be a secret name: "
                f"{self.openrouter_secret!r}"
            )

    @classmethod
    def from_table(cls, table: Mapping[str, object]) -> PrAfConfig:
        """The configuration `[pr_automation.pr_af]` declares, every key it leaves out at
        its default. A key this table does not know is refused, never ignored."""
        known = {field.name for field in dataclasses.fields(cls)}
        unknown = sorted(set(table) - known)
        if unknown:
            raise ValueError(f"pr_automation.pr_af does not know {', '.join(unknown)}")
        return cls(**table)  # type: ignore[arg-type]
