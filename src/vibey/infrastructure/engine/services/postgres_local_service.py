# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import getpass
import os
import shutil
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Final

from vibey.infrastructure.engine.models.postgres_command_result import PostgresCommandResult
from vibey.infrastructure.engine.models.postgres_install_result import PostgresInstallResult
from vibey.infrastructure.engine.models.postgres_status import PostgresStatus
from vibey.infrastructure.engine.services.interfaces.postgres_local_service_interface import (
    PostgresLocalServiceInterface,
)
from vibey.infrastructure.engine.services.postgres import Postgres


class PostgresLocalService(PostgresLocalServiceInterface):
    """Discover and explicitly install a local PostgreSQL service.

    The package-manager commands are intentionally small, fixed argv lists.
    No command runs from ``status``; installation only runs after the caller
    selected an install command or doctor flag.  Homebrew, pacman (Arch Linux,
    8.h), apt-get and dnf are covered; an unsupported host receives an
    actionable diagnostic.
    """

    ARCH_POSTGRES_DATA: Final = "/var/lib/postgres/data"

    #: Accounts `_create_login_role` leaves alone. The server owns `postgres`, and `vibey` and
    #: `vibey_app` are the roles `vibey install --database` makes and keeps the passwords of.
    NO_LOGIN_ROLE_FOR: Final = ("root", "postgres", "vibey", "vibey_app")

    def __init__(
        self,
        *,
        command_runner: Postgres.CommandRunner = Postgres._run_command,
        which: Postgres.Which = shutil.which,
        platform: str | None = None,
        effective_uid: Callable[[], int] | None = None,
        login_user: Callable[[], str] | None = None,
    ) -> None:
        self._run = command_runner
        self._which = which
        self._platform = platform or sys.platform
        self._effective_uid: Callable[[], int] = (
            effective_uid if effective_uid is not None else getattr(os, "geteuid", lambda: 1)
        )
        self._login_user: Callable[[], str] = login_user or (
            lambda: os.environ.get("SUDO_USER") or getpass.getuser()
        )
        self._brew_prefix: Path | None = None

    def status(self) -> PostgresStatus:
        """Inspect client binaries, version support, and local readiness."""
        self._discover_brew_prefix()
        version_tool = self._find_first("pg_config", "psql")
        ready_tool = self._find("pg_isready")
        if version_tool is None:
            return PostgresStatus(
                installed=False,
                running=False,
                supported=False,
                version=None,
                detail=(
                    "PostgreSQL client tools are not installed; "
                    f"vibey requires PostgreSQL {Postgres.POSTGRES_MIN_MAJOR}+"
                ),
            )

        version_result = self._run((version_tool, "--version"))
        version = Postgres.parse_postgres_version(version_result.stdout)
        if version is None and version_result.returncode == 0:
            version = Postgres.parse_postgres_version(version_result.stderr)
        if version is None:
            detail = "PostgreSQL is installed but its version could not be determined"
            return PostgresStatus(
                installed=True,
                running=False,
                supported=False,
                version=None,
                detail=detail,
            )

        if not version.supported:
            return PostgresStatus(
                installed=True,
                running=False,
                supported=False,
                version=version,
                detail=(
                    f"PostgreSQL {version} is below vibey's {Postgres.POSTGRES_MIN_MAJOR}+ support floor"
                ),
            )

        if ready_tool is None:
            return PostgresStatus(
                installed=True,
                running=False,
                supported=True,
                version=version,
                detail="PostgreSQL is installed but pg_isready is not on PATH",
            )

        readiness = self._run(
            (ready_tool, "-h", "localhost", "-p", str(Postgres.POSTGRES_LOCAL_PORT))
        )
        if readiness.returncode == 0:
            detail = f"PostgreSQL {version} is accepting local connections"
            running = True
        else:
            detail = f"PostgreSQL {version} is installed but not accepting local connections"
            running = False
        return PostgresStatus(
            installed=True,
            running=running,
            supported=True,
            version=version,
            detail=detail,
        )

    def install(self) -> PostgresInstallResult:
        """Install and start a supported local PostgreSQL (the pinned major on Homebrew)."""
        before = self.status()
        if before.ready:
            return PostgresInstallResult(
                ok=True,
                changed=False,
                detail=f"{before.detail}; no installation was needed",
                status=before,
            )

        package_manager = self._package_manager()
        if package_manager is None:
            detail = self._unsupported_platform_detail()
            return PostgresInstallResult(
                ok=False,
                changed=False,
                detail=detail,
                status=before,
            )

        commands: list[tuple[str, ...]] = []
        if package_manager == "brew":
            ok, detail = self._install_brew(before, commands)
        elif package_manager == "pacman":
            ok, detail = self._install_pacman(commands)
        elif package_manager == "apt-get":
            ok, detail = self._install_apt(before, commands)
        else:
            ok, detail = self._install_dnf(before, commands)

        if not ok:
            return PostgresInstallResult(
                ok=False,
                changed=bool(commands),
                detail=detail,
                status=self.status(),
                commands=tuple(commands),
            )

        after = self.status()
        if not after.ready:
            return PostgresInstallResult(
                ok=False,
                changed=bool(commands),
                detail=f"{detail}; verification failed: {after.detail}",
                status=after,
                commands=tuple(commands),
            )
        return PostgresInstallResult(
            ok=True,
            changed=bool(commands),
            detail=f"{detail}; {after.detail}; {Postgres.SCRAM_REQUIRED_NOTE}",
            status=after,
            commands=tuple(commands),
        )

    def _find(self, name: str) -> str | None:
        if self._brew_prefix is not None:
            candidate = self._brew_prefix / "bin" / name
            if candidate.exists():
                return str(candidate)
        return self._which(name)

    def _discover_brew_prefix(self) -> None:
        """Find an installed versioned Homebrew formula even when it is unlinked."""
        if self._brew_prefix is not None or self._which("brew") is None:
            return
        formula = f"postgresql@{Postgres.POSTGRES_INSTALL_MAJOR}"
        result = self._run(("brew", "--prefix", formula))
        if result.returncode == 0 and result.stdout.strip():
            self._brew_prefix = Path(result.stdout.strip())

    def _find_first(self, *names: str) -> str | None:
        for name in names:
            found = self._find(name)
            if found is not None:
                return found
        return None

    def tool(self, name: str) -> str | None:
        """Where a PostgreSQL client tool (`psql`, ...) is: Homebrew's versioned formula first,
        which is keg-only and so not on PATH, then PATH. Runs `brew --prefix` at most once."""
        self._discover_brew_prefix()
        return self._find(name)

    def package_manager(self) -> str | None:
        """The package manager `install` would use (`brew`, `pacman`, `apt-get` or `dnf`), or
        None when the host has none of them. Looks for the binaries only; runs nothing."""
        return self._package_manager()

    def _package_manager(self) -> str | None:
        for candidate in ("brew", "pacman", "apt-get", "dnf"):
            if self._which(candidate) is not None:
                return candidate
        return None

    def _install_brew(
        self, before: PostgresStatus, commands: list[tuple[str, ...]]
    ) -> tuple[bool, str]:
        formula = f"postgresql@{Postgres.POSTGRES_INSTALL_MAJOR}"
        if (not before.installed or not before.supported) and not self._run_step(
            ("brew", "install", formula), commands
        ):
            return False, "Homebrew could not install PostgreSQL"
        if self._brew_prefix is None:
            prefix = self._run_step_result(("brew", "--prefix", formula), commands)
            if prefix.returncode == 0 and prefix.stdout.strip():
                self._brew_prefix = Path(prefix.stdout.strip())
        if not self._run_step(("brew", "services", "start", formula), commands):
            return False, "Homebrew installed PostgreSQL but could not start its service"
        return True, f"Homebrew installed/started PostgreSQL {Postgres.POSTGRES_INSTALL_MAJOR}"

    def _install_pacman(self, commands: list[tuple[str, ...]]) -> tuple[bool, str]:
        install = self._privileged(("pacman", "-S", "--needed", "--noconfirm", "postgresql"))
        if install is None:
            return False, "pacman needs root or sudo to install PostgreSQL"
        if not self._run_step(install, commands):
            return False, "pacman could not install PostgreSQL"
        # pacman leaves no cluster behind; initdb refuses a directory that already has one.
        present = self._privileged(("test", "-e", f"{self.ARCH_POSTGRES_DATA}/PG_VERSION"))
        if present is None or not self._run_step(present, commands):
            initdb = self._as_postgres(
                ("initdb", "--locale=C.UTF-8", "--encoding=UTF8", "-D", self.ARCH_POSTGRES_DATA)
            )
            if not self._run_step(initdb, commands):
                return False, "PostgreSQL was installed but its data directory could not initialize"
        start = self._service_start("postgresql")
        if start is None:
            return False, "PostgreSQL was installed but no service manager was found"
        if not self._run_step(start, commands):
            return False, "PostgreSQL was installed but its service could not start"
        return self._create_login_role(commands)

    def _create_login_role(self, commands: list[tuple[str, ...]]) -> tuple[bool, str]:
        """A fresh Arch cluster has only the `postgres` role; give the person one of their own.

        No database is made: `vibey install --database` makes it, and refuses one it did not.
        """
        user = self._login_user()
        installed = "pacman installed/started PostgreSQL"
        if user in self.NO_LOGIN_ROLE_FOR:
            return True, f"{installed}; no login role was created for {user}"
        result = self._run_step_result(
            self._as_postgres(("createuser", "--createdb", user)), commands
        )
        if result.returncode != 0 and "already exists" not in result.stderr:
            failed = f"PostgreSQL is running but the role for {user} could not be created"
            return False, f"{failed}: {result.stderr.strip()}"
        return True, f"{installed}; role {user} is ready"

    def _as_postgres(self, argv: tuple[str, ...]) -> tuple[str, ...]:
        """`argv` run as the `postgres` account. Only reached after a privileged install
        succeeded, so without root there is sudo."""
        if self._effective_uid() == 0:
            return ("runuser", "-u", "postgres", "--", *argv)
        return ("sudo", "-u", "postgres", *argv)

    def _install_apt(
        self, before: PostgresStatus, commands: list[tuple[str, ...]]
    ) -> tuple[bool, str]:
        del before
        update = self._privileged(("apt-get", "update"))
        install = self._privileged(("apt-get", "install", "-y", "postgresql"))
        if update is None or install is None:
            return False, "apt-get needs root or sudo to install PostgreSQL"
        if not self._run_step(update, commands):
            return False, "apt-get could not refresh package metadata"
        if not self._run_step(install, commands):
            return False, "apt-get could not install PostgreSQL"
        start = self._service_start("postgresql")
        if start is None:
            return False, "PostgreSQL was installed but no service manager was found"
        if not self._run_step(start, commands):
            return False, "PostgreSQL was installed but its service could not start"
        return True, "apt-get installed/started PostgreSQL"

    def _install_dnf(
        self, before: PostgresStatus, commands: list[tuple[str, ...]]
    ) -> tuple[bool, str]:
        install = self._privileged(("dnf", "install", "-y", "postgresql-server"))
        if install is None:
            return False, "dnf needs root or sudo to install PostgreSQL"
        if not self._run_step(install, commands):
            return False, "dnf could not install PostgreSQL"
        initdb = self._which("postgresql-setup")
        if not before.installed and initdb is not None:
            init_command = self._privileged((initdb, "--initdb", "--unit", "postgresql"))
            if init_command is None:
                return False, "PostgreSQL was installed but initdb needs root or sudo"
            if not self._run_step(init_command, commands):
                return False, "PostgreSQL was installed but its data directory could not initialize"
        start = self._service_start("postgresql")
        if start is None:
            return False, "PostgreSQL was installed but no service manager was found"
        if not self._run_step(start, commands):
            return False, "PostgreSQL was installed but its service could not start"
        return True, "dnf installed/started PostgreSQL"

    def _service_start(self, service: str) -> tuple[str, ...] | None:
        if self._which("systemctl") is not None:
            return self._privileged(("systemctl", "enable", "--now", service))
        if self._which("service") is not None:
            return self._privileged(("service", service, "start"))
        return None

    def _privileged(self, argv: tuple[str, ...]) -> tuple[str, ...] | None:
        if self._effective_uid() == 0:
            return argv
        if self._which("sudo") is None:
            return None
        return ("sudo", *argv)

    def _run_step_result(
        self, argv: tuple[str, ...], commands: list[tuple[str, ...]]
    ) -> PostgresCommandResult:
        commands.append(argv)
        return self._run(argv)

    def _run_step(self, argv: tuple[str, ...], commands: list[tuple[str, ...]]) -> bool:
        return self._run_step_result(argv, commands).returncode == 0

    def _unsupported_platform_detail(self) -> str:
        host = self._platform
        if host.startswith("win"):
            return "Windows is not a supported vibey host; install PostgreSQL on macOS/Linux"
        return (
            f"could not find Homebrew, pacman, apt-get, or dnf on {host}; "
            f"install PostgreSQL {Postgres.POSTGRES_MIN_MAJOR}+ and re-run `vibey doctor`"
        )
