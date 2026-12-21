# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from vibey.infrastructure.gh.models.forge_kind import ForgeKind
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.runners_config_interface import (
    RunnersConfigInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.platform_config import PlatformConfig


@dataclass(frozen=True)
class RunnersConfig(RunnersConfigInterface):
    """The sovereign review runner this repository registers, declared (sub-doctrine 12.c).

    `[pr_automation.fallback]` says a sovereign lane exists and which label it schedules
    onto; this says how the machine that serves it is stood up -- which repository it
    registers with, what its LaunchAgent is called, where its supervisor lives, and which
    credential it may use. `vibey-gh runner install` renders all of it from here, so the
    runner can be restored from a clone rather than from one operator's home directory.
    The label is `[pr_automation.fallback] runner_label` and is never declared twice (10.e).
    """

    # owner/name the runner registers with. Empty derives it from `[platform] repository`,
    # so a repository that already names itself there says nothing twice.
    repository: str = ""
    # The launchd Label is `<unit_prefix>-<repository name>`. A prefix rather than a whole
    # label so `runner cleanup` can find every agent this family ever installed, including
    # ones for repositories the tree no longer declares.
    unit_prefix: str = "org.vibey.runner"
    # Where the supervisor, its Dockerfile and entrypoint are installed on the host.
    install_dir: str = "~/.local/share/vibey-runner"
    launch_agents_dir: str = "~/Library/LaunchAgents"
    log_dir: str = "~/Library/Logs"
    # The runner's OWN gh configuration: a file-based login made with
    # `gh auth login --insecure-storage`, separate from the operator's keyring login,
    # holding a fine-grained token scoped to this one repository.
    gh_config_dir: str = "~/.config/gh-runner"
    image: str = "vibey-runner:latest"
    # The actions/runner release the image is built from; the Dockerfile has no default.
    runner_version: str = "2.337.0"
    # The model endpoint as the CONTAINER sees it. The host side is
    # `[pr_automation.fallback] base_url`; only the name of the host differs.
    container_model_url: str = "http://host.docker.internal:11434"
    # The egress gate (ADR-0083, 2026-10-09). On, the job container sits on a Docker network
    # with no route out, and the only things it can reach are a gate container that forwards
    # the model server's four endpoints and `CONNECT`s to `egress_allow` on 443. Off, it
    # reaches every port on the host through `host-gateway` -- which is how an agent's shell
    # reached the host's Postgres and RabbitMQ, because the agent's `allow_network=False` is an
    # environment variable, not a boundary. Turn it off only for a runner that holds nothing.
    egress_gate: bool = True
    # The gate's container name, which is also its DNS name on the internal network and the
    # host the job's proxy and model URL point at; and the network's name.
    egress_name: str = "vibey-egress"
    egress_network: str = "vibey-runner-net"
    # Host patterns the gate will tunnel to on 443 (`fnmatch`; `*` only in the first label).
    egress_allow: tuple[str, ...] = InfrastructureGhConfig._EGRESS_ALLOW
    # Refuse to hold a laptop awake on battery just to idle-poll for a job.
    require_ac: bool = True
    # launchd's ThrottleInterval: every refusal resolves on a human timescale.
    throttle_seconds: int = 120
    # Consecutive runner failures before the supervisor stops rather than spins.
    max_failures: int = 5
    # How long `runner install --load` waits for launchd to finish taking the old supervisor
    # down before it loads the new one. `launchctl bootout` returns while the service is still
    # being torn down (the supervisor traps TERM, removes the egress gate and reaps runners), and
    # a `bootstrap` into that window fails with exit 5, "Input/output error". Seconds.
    launchd_settle_seconds: int = 60
    # launchd starts a job with a near-empty PATH; docker and gh must be reachable from it.
    # The heartbeat timer runs with the same PATH, and git must be reachable from it too.
    path: str = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
    # The heartbeat timer (`vibey-gh heartbeat install`, ADR-0060). Which service manager
    # runs it: "launchd", "systemd", or empty to pick by platform (macOS launchd, Linux
    # systemd).
    heartbeat_scheduler: str = ""
    # Minutes between beats. 0 takes half of `[pr_automation.fallback]
    # heartbeat_max_age_minutes`; anything over half is refused at install, so one missed
    # beat never stales the lane.
    heartbeat_interval_minutes: int = 0
    # The interpreter the timer runs `python -c "from vibey.cli.gh.services.cli import Cli; raise SystemExit(Cli.main())"` with, and the one the clone's
    # pre-push hook asks for its scope decision. The default is where `uv tool install vibey-engine`
    # puts it on macOS and Linux alike; empty is the one running the install. Either way it,
    # and the vibey_gh it imports, must live outside any temporary directory and any git work
    # tree -- which is why `uv run` inside a checkout cannot be it.
    heartbeat_python: str = "~/.local/share/uv/tools/vibey-engine/bin/python"
    # Where the timer logs and records each beat. Empty is `log_dir` under launchd and
    # `~/.local/state/vibey-gh` under systemd.
    heartbeat_log_dir: str = ""
    # The repository the heartbeat timer owns and pushes from: a clone with no working tree,
    # the repository's remote, the runner's own credential and a pre-push gate rendered by
    # the timer's own vibey-gh. Empty is `<install_dir>/heartbeat-<repository name>`, durable
    # beside the runner's files. Refused under a temporary directory or inside a checkout.
    heartbeat_clone_dir: str = ""
    # Where the systemd user units are written.
    systemd_user_dir: str = "~/.config/systemd/user"

    @staticmethod
    def _egress_problem(pattern: str) -> str:
        """Why an allowlist entry is refused, or "". An entry is an exact host name, or `*.`
        and a domain: the wildcard is the WHOLE first label (never `prefix*`, which matches a
        name anyone can register), and the domain must not be a shared-hosting one or a
        country-code second level, where the wildcard would allow hosts an attacker controls."""
        if InfrastructureGhConfig._EGRESS_HOST_RE.fullmatch(pattern) is None:
            return "must be lower-case letters, digits, dots, dashes and one leading `*.`"
        labels = pattern.split(".")
        if len(labels) < 2 or "" in labels:
            return "must be a host name with at least two labels"
        if any("*" in label for label in labels[1:]) or ("*" in labels[0] and labels[0] != "*"):
            return "a wildcard may only be a whole first label (`*.example.com`)"
        if labels[0] == "*":
            base = labels[1:]
            domain = ".".join(base)
            if len(base) < 2:
                return "a wildcard over a whole top-level domain allows every host under it"
            if len(base[-1]) == 2 and len(base[-2]) <= 3:
                return "a wildcard over a country-code second level (`co.uk`) allows every host"
            if any(
                domain == shared or domain.endswith("." + shared)
                for shared in InfrastructureGhConfig._SHARED_HOSTING
            ):
                return f"a wildcard over {domain} allows hosts anyone can register"
        return ""

    @property
    def model_url_in_container(self) -> str:
        """The model endpoint as the job container sees it: the gate's forwarder while the
        gate is on (the host's own address is unreachable from the internal network), else
        `container_model_url`. One answer, so the URL is never declared twice (10.e)."""
        return f"http://{self.egress_name}:11434" if self.egress_gate else self.container_model_url

    def __post_init__(self) -> None:
        if self.repository and not InfrastructureGhConfig._RUNNER_SLUG_RE.fullmatch(
            self.repository
        ):
            raise ValueError(f"runners.repository must be owner/name: {self.repository!r}")
        if not InfrastructureGhConfig._RUNNER_PREFIX_RE.fullmatch(self.unit_prefix):
            raise ValueError(
                "runners.unit_prefix must be letters, digits, dots and dashes:"
                f" {self.unit_prefix!r}"
            )
        for name in (
            "install_dir",
            "launch_agents_dir",
            "log_dir",
            "gh_config_dir",
            "systemd_user_dir",
        ):
            value = getattr(self, name)
            if not value.startswith(("/", "~/")):
                raise ValueError(f"runners.{name} must be absolute or start with ~/: {value!r}")
        for name in ("heartbeat_python", "heartbeat_log_dir", "heartbeat_clone_dir"):
            value = getattr(self, name)
            if value and not value.startswith(("/", "~/")):
                raise ValueError(
                    f"runners.{name} must be empty, absolute, or start with ~/: {value!r}"
                )
        if self.heartbeat_scheduler not in ("", "launchd", "systemd"):
            raise ValueError(
                "runners.heartbeat_scheduler must be empty, launchd or systemd:"
                f" {self.heartbeat_scheduler!r}"
            )
        # `type(...) is int`: TOML hands a float or a bool through unchanged.
        if (
            type(self.heartbeat_interval_minutes) is not int
            or not 0 <= self.heartbeat_interval_minutes <= 720
        ):
            raise ValueError("runners.heartbeat_interval_minutes must be a whole number 0-720")
        if self.shares_operator_gh_dir(Path(os.path.expanduser("~")), os.environ):
            raise ValueError(
                f"runners.gh_config_dir {self.gh_config_dir!r} must be a directory of its own,"
                " not gh's default (whose login the macOS keyring holds, where launchd cannot"
                " read it)"
            )
        for name in ("image", "path"):
            if not getattr(self, name).strip():
                raise ValueError(f"runners.{name} must not be empty")
        if not InfrastructureGhConfig._RUNNER_VERSION_RE.fullmatch(self.runner_version):
            raise ValueError(f"runners.runner_version must be X.Y.Z: {self.runner_version!r}")
        if type(self.egress_gate) is not bool:
            raise ValueError("runners.egress_gate must be true or false")
        for name in ("egress_name", "egress_network"):
            if not InfrastructureGhConfig._RUNNER_PREFIX_RE.fullmatch(getattr(self, name)):
                raise ValueError(
                    f"runners.{name} must be letters, digits, dots and dashes:"
                    f" {getattr(self, name)!r}"
                )
        # TOML hands a list through; a frozen dataclass is rebuilt, not edited.
        object.__setattr__(self, "egress_allow", tuple(self.egress_allow))
        if self.egress_gate and not self.egress_allow:
            raise ValueError(
                "runners.egress_allow must name at least one host while the gate is on"
            )
        for pattern in self.egress_allow:
            problem = self._egress_problem(str(pattern))
            if problem:
                raise ValueError(f"runners.egress_allow {pattern!r}: {problem}")
        if not self.container_model_url.startswith(("http://", "https://")):
            url = self.container_model_url
            raise ValueError(f"runners.container_model_url must be an http(s) URL: {url!r}")
        if not 10 <= self.throttle_seconds <= 3600:
            raise ValueError("runners.throttle_seconds must be between 10 and 3600")
        if not 1 <= self.max_failures <= 100:
            raise ValueError("runners.max_failures must be between 1 and 100")
        if (
            type(self.launchd_settle_seconds) is not int
            or not 0 <= self.launchd_settle_seconds <= 600
        ):
            raise ValueError("runners.launchd_settle_seconds must be a whole number 0-600")

    def resolved_gh_config_dir(self, home: Path) -> Path:
        """`gh_config_dir` against `home`, with `..` and every symlink resolved."""
        declared = self.gh_config_dir
        path = home / declared[2:] if declared.startswith("~/") else Path(declared)
        return Path(os.path.realpath(path))

    def shares_operator_gh_dir(self, home: Path, environ: Mapping[str, str]) -> bool:
        """Whether `gh_config_dir` IS gh's own default directory, however it is spelled.

        gh's default is `$XDG_CONFIG_HOME/gh` when that is set, else `~/.config/gh`. Both are
        refused, since an operator with XDG set may still keep a login in the other. The
        comparison is between resolved paths, so an absolute spelling, a `..` or a symlink
        cannot route the runner onto the operator's keyring-backed login.
        """
        defaults = [home / ".config" / "gh"]
        if environ.get("XDG_CONFIG_HOME"):
            defaults.append(Path(environ["XDG_CONFIG_HOME"]) / "gh")
        mine = self.resolved_gh_config_dir(home)
        return any(Path(os.path.realpath(default)) == mine for default in defaults)

    def registration(self, platform: PlatformConfig) -> tuple[str, str, str]:
        """`(owner/name, registration URL, problem)`; the problem is empty when resolvable."""
        if platform.kind != ForgeKind.GITHUB.value:
            kind = platform.kind
            return (
                "",
                "",
                f"the sovereign runner is a GitHub Actions runner; [platform] kind is {kind}",
            )
        slug = self.repository or platform.repository
        if not slug:
            return (
                "",
                "",
                "runners.repository is empty and [platform] names no repository to derive it from",
            )
        return slug, f"https://{platform.host or 'github.com'}/{slug}", ""
