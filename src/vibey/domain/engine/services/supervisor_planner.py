# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import Literal

from vibey.domain.engine.models.supervised_service import SupervisedService
from vibey.domain.engine.models.supervisor import Supervisor
from vibey.domain.engine.models.supervisor_paths import SupervisorPaths
from vibey.domain.engine.models.supervisor_settings import SupervisorSettings
from vibey.domain.engine.services.interfaces.supervisor_planner_interface import (
    SupervisorPlannerInterface,
)

type RestartPolicy = Literal["on-failure", "always"]


class SupervisorPlanner(SupervisorPlannerInterface):
    """Declared by `interfaces/supervisor_interface.py::SupervisorPlannerInterface`."""

    def names(self, settings: SupervisorSettings) -> tuple[tuple[str, str], ...]:
        """(name, label) of every supervised service: what `status` and `doctor` ask
        the service manager about, without resolving a single path."""
        names = (
            (Supervisor.WORKER, Supervisor.DELIVERY) if settings.delivery else (Supervisor.WORKER,)
        )
        if settings.state_sync:
            names = (*names, Supervisor.STATE_SYNC)
        names = (*settings.loops, *names)
        return tuple((name, f"{settings.label_prefix}.{name}") for name in names)

    def services(
        self, settings: SupervisorSettings, paths: SupervisorPaths
    ) -> tuple[SupervisedService, ...]:
        if settings.delivery_interval_seconds < 1:
            raise ValueError("[supervisor] delivery_interval_seconds must be at least 1")
        if settings.state_sync and settings.state_sync_interval_seconds < 1:
            raise ValueError("[supervisor] state_sync_interval_seconds must be at least 1")
        if settings.state_sync and not paths.state_env_file:
            raise ValueError("the state sync's environment file was not resolved")
        launcher = (paths.vibey, "supervisor", "exec", "--env-file", paths.env_file, "--")
        worker = SupervisedService(
            name=Supervisor.WORKER,
            label=f"{settings.label_prefix}.{Supervisor.WORKER}",
            argv=(*launcher, paths.vibey, "worker", "--all-projects", *settings.worker_args),
            working_directory=paths.repo,
            log_path=f"{paths.log_dir}/{Supervisor.WORKER}.log",
        )
        planned = (
            *(self._loop(settings, paths, launcher, name) for name in settings.loops),
            worker,
            *self._delivery(settings, paths, launcher),
        )
        if not settings.state_sync:
            return planned
        # Its own environment file: the sync's DSN may write every table (ADR-0086), so it
        # is never in the file the worker reads (ADR-0055).
        state_sync = SupervisedService(
            name=Supervisor.STATE_SYNC,
            label=f"{settings.label_prefix}.{Supervisor.STATE_SYNC}",
            argv=(
                paths.vibey,
                "supervisor",
                "exec",
                "--env-file",
                paths.state_env_file,
                "--",
                paths.vibey,
                "state",
                "sync",
                "--every",
                str(settings.state_sync_interval_seconds),
                *settings.state_sync_args,
            ),
            working_directory=paths.repo,
            log_path=f"{paths.log_dir}/{Supervisor.STATE_SYNC}.log",
        )
        return (*planned, state_sync)

    def acp_services(
        self,
        settings: SupervisorSettings,
        paths: SupervisorPaths,
        *,
        names: tuple[str, ...],
        restart: RestartPolicy,
    ) -> tuple[SupervisedService, ...]:
        """The units `vibey acp` loads (ADR-0101), in `names` order: the hub runs `vibey serve`,
        the worker as `services` runs it, each through `vibey supervisor exec`, and the SearXNG
        runs `vibey searxng serve` with no environment file (ADR-0102); each logs to
        `<log_dir>/<name>.log`. Never the delivery bridge or the state sync."""
        if not Supervisor.LABEL.fullmatch(f"{settings.label_prefix}.{Supervisor.WORKER}"):
            raise ValueError(
                "[supervisor] label_prefix must be letters, digits, '.', '_' or '-', starting "
                "with a letter or digit, at most 121 characters"
            )
        for key in ("restart_seconds", "start_limit_interval_seconds", "start_limit_burst"):
            if getattr(settings, key) < 1:
                raise ValueError(f"[supervisor] {key} must be at least 1")
        launcher = (paths.vibey, "supervisor", "exec", "--env-file", paths.env_file, "--")
        commands = {
            Supervisor.HUB: (paths.vibey, "serve"),
            Supervisor.WORKER: (paths.vibey, "worker", "--all-projects", *settings.worker_args),
            **{loop: (paths.vibey, "loop-service", "--loop", loop) for loop in Supervisor.LOOPS},
        }
        planned: list[SupervisedService] = []
        for name in names:
            if name not in Supervisor._ACP_NAMES:
                raise ValueError(
                    f"vibey acp keeps hub or worker (and its loop services and SearXNG) running, not {name!r}"
                )
            label = f"{settings.label_prefix}.{name}"
            # The SearXNG unit names its own label to serve, so a unit left loaded from an
            # earlier `label_prefix` refuses rather than running beside the current one.
            argv = (
                (paths.vibey, Supervisor.SEARXNG, "serve", "--label", label)
                if name == Supervisor.SEARXNG
                else (*launcher, *commands[name])
            )
            planned.append(
                SupervisedService(
                    name=name,
                    label=label,
                    argv=argv,
                    working_directory=paths.repo,
                    log_path=f"{paths.log_dir}/{name}.log",
                    restart=restart,
                )
            )
        return tuple(planned)

    @staticmethod
    def _loop(
        settings: SupervisorSettings,
        paths: SupervisorPaths,
        launcher: tuple[str, ...],
        name: str,
    ) -> SupervisedService:
        if name not in Supervisor.LOOPS:
            raise ValueError(f"there is no loop service called {name!r}")
        return SupervisedService(
            name=name,
            label=f"{settings.label_prefix}.{name}",
            argv=(*launcher, paths.vibey, "loop-service", "--loop", name),
            working_directory=paths.repo,
            log_path=f"{paths.log_dir}/{name}.log",
        )

    @staticmethod
    def _delivery(
        settings: SupervisorSettings, paths: SupervisorPaths, launcher: tuple[str, ...]
    ) -> tuple[SupervisedService, ...]:
        if not settings.delivery:
            return ()
        delivery = SupervisedService(
            name=Supervisor.DELIVERY,
            label=f"{settings.label_prefix}.{Supervisor.DELIVERY}",
            argv=(
                *launcher,
                paths.python,
                f"{paths.repo}/{Supervisor.DELIVERY_SCRIPT}",
                "--repo",
                paths.repo,
                "--interval",
                str(settings.delivery_interval_seconds),
                *settings.delivery_args,
            ),
            working_directory=paths.repo,
            log_path=f"{paths.log_dir}/{Supervisor.DELIVERY}.log",
        )
        return (delivery,)

    def under(self, path: str, roots: tuple[str, ...]) -> str:
        """The root `path` lies in or under, or "": the check that keeps a supervised
        service's files off storage a reboot empties (10.h, ADR-0057)."""
        for root in roots:
            base = root.rstrip("/")
            if path.rstrip("/") == base or path.startswith(base + "/"):
                return base
        return ""
