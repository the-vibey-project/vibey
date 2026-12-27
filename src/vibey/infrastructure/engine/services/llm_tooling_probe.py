# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Reads, per client, which of vibey's LLM-facing surfaces are in place (SP-ACP).

`vibey connect`, `vibey doctor` and `vibey acp`'s doctor step report the same findings
(`domain/llm_tooling.py`). This adapter only reads, and it reads like a file it does not trust,
because some of what it reads is: a project-scope client's config (Claude Code's `.mcp.json`,
VS Code's `.vscode/mcp.json`) is a file in whatever folder vibey runs in -- for `vibey acp`, the
repository an editor opened.

- **Never through a symbolic link.** A config file or Claude Code's plugin record that is a
  link is reported, not read (`O_NOFOLLOW`), as `vibey connect` refuses to write through one.
- **Regular files only, bounded.** It opens with `O_NONBLOCK` and reads only a regular file of
  at most `MAX_BYTES`: a FIFO or a device in a config's place is reported, never read.
- **Inside the scope's root only.** A config whose folder resolves (symlinks followed) outside
  the home folder (user scope) or the project folder (project scope) is reported, not read.
- **The entry `vibey connect` would write.** An entry counts as present only when it runs the
  same pinned launcher (the running install's own `vibey`, or the Python fallback) with vibey's
  arguments first, so a config pointing at another `vibey` says so; the person's own `env` and
  extra flags do not matter.
- **Total.** A file that cannot be parsed (nested too deeply included) is reported, and a folder
  that cannot be looked into (`PermissionError`) counts as absent: reading never raises.

Declared by `interfaces/llm_tooling_probe_interface.py`.
"""

from __future__ import annotations

import errno
import importlib.resources
import json
import os
import shlex
import stat
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Final

from vibey.domain.engine.models.client_tooling import ClientTooling
from vibey.domain.engine.models.host_client_error import HostClientError
from vibey.domain.engine.models.tooling_finding import ToolingFinding
from vibey.domain.engine.services.client_homes import ClientHomes
from vibey.domain.engine.services.host_client_spec import HostClientSpec
from vibey.domain.engine.services.host_clients import HostClients
from vibey.domain.engine.services.interfaces.host_clients_interface import HostClientsInterface
from vibey.domain.engine.services.interfaces.llm_tooling_interface import LlmToolingInterface
from vibey.domain.engine.services.llm_tooling import LlmTooling
from vibey.infrastructure.engine.services.interfaces.llm_tooling_probe_interface import (
    LlmToolingProbeInterface,
)


class LlmToolingProbe(LlmToolingProbeInterface):
    """Declared by `interfaces/llm_tooling_probe_interface.py::LlmToolingProbeInterface`."""

    PLUGIN_RECORD: Final = Path("plugins") / "installed_plugins.json"

    """Where Claude Code records the plugins it installed, under its own folder (`~/.claude`, or
`CLAUDE_CONFIG_DIR`)."""

    PROJECT_SKILLS: Final = Path(".claude") / "skills"

    """Claude Code's skills folder inside a project, which it reads too."""

    REPOSITORY_SKILL: Final = (
        f"copy .agents/skills/{LlmTooling.SKILL_NAME} from https://github.com/the-vibey-project/vibey "
        "into ~/.codex/skills/"
    )

    MAX_BYTES: Final = 1 << 20

    def __init__(
        self,
        *,
        launcher: Callable[[], str | None],
        catalog: HostClientsInterface = HostClients.host_client_catalog(),
        tooling: LlmToolingInterface = LlmTooling.llm_tooling(),
        home_dir: Callable[[], Path] = Path.home,
        project_dir: Callable[[], Path] = Path.cwd,
        platform: str = sys.platform,
        python_executable: str = sys.executable,
        shipped_skill: Callable[[], Path | None] | None = None,
        environ: Mapping[str, str] = os.environ,
    ) -> None:
        self._launcher = launcher
        self._catalog = catalog
        self._tooling = tooling
        self._home_dir = home_dir
        self._project_dir = project_dir
        self._platform = platform
        self._python = python_executable
        self._shipped = shipped_skill or self.shipped_skill
        self._environ = environ

    def detected(self) -> tuple[HostClientSpec, ...]:
        home = str(self._home_dir())
        homes = self._homes(home)
        return tuple(
            spec
            for spec in self._catalog.all()
            if self._is(
                Path(spec.presence_path(home_dir=home, platform=self._platform, homes=homes)),
                Path.is_dir,
            )
        )

    def _homes(self, home: str) -> ClientHomes:
        """Where the person moved clients' config (`XDG_CONFIG_HOME`, `CODEX_HOME`,
        `CLAUDE_CONFIG_DIR`, a Flatpak Zed), from this process's environment."""
        return ClientHomes.from_environ(
            self._environ, home_dir=home, platform=self._platform, is_dir=os.path.isdir
        )

    def findings(self, client_ids: Sequence[str] | None = None) -> tuple[ToolingFinding, ...]:
        specs = self._catalog.resolve_clients(client_ids) if client_ids else self.detected()
        home, project = self._home_dir(), self._project_dir()
        launcher = self._launcher()
        homes = self._homes(str(home))
        plugin = self._plugin_installed(Path(homes.claude(str(home))))
        install = self._skill_install(Path(homes.codex(str(home))) / "skills", home)
        found: list[ToolingFinding] = []
        for spec in specs:
            entry, detail = self._entry(spec, launcher, home, project)
            tooling = ClientTooling(
                entry,
                detail,
                plugin_installed=plugin and spec.client_id == "claude_code",
                skill_at=self._skill_at(spec, home, project, homes),
                skill_install=install,
            )
            found.extend(self._tooling.findings(spec, tooling))
        return tuple(found)

    @staticmethod
    def shipped_skill() -> Path | None:
        """The `vibey-chat-driver` skill folder this install carries: in the wheel
        (`vibey/infrastructure/skills/marketplace/plugins/...`), or in the source tree an editable install runs
        from."""
        try:
            package = Path(str(importlib.resources.files("vibey"))) / "infrastructure" / "skills"
        except ModuleNotFoundError:  # pragma: no cover - vibey-engine is always importable
            return None
        within = Path("plugins") / "vibey" / "skills" / LlmTooling.SKILL_NAME
        for root in (package / "marketplace", package.parents[3]):
            if (root / within / "SKILL.md").is_file():
                return root / within
        return None  # pragma: no cover - a broken install

    def _entry(
        self, spec: HostClientSpec, launcher: str | None, home: Path, project: Path
    ) -> tuple[LlmTooling.EntryState, str]:
        target = Path(
            spec.config_path(
                home_dir=str(home),
                project_dir=str(project),
                platform=self._platform,
                homes=self._homes(str(home)),
            )
        )
        shown = self._shown(target, home)
        root, where = (
            (home, "your home folder") if spec.scope == "user" else (project, "the project folder")
        )
        if not Path(os.path.realpath(target.parent)).is_relative_to(os.path.realpath(root)):
            return "refused", f"{shown} is not inside {where}; vibey neither reads nor writes it"
        text, refused = self._read(target, shown)
        if refused is not None:
            return "refused", refused
        if text is None:
            return "missing", f"no {shown}"
        launch = self._catalog.resolve_launch(
            which_vibey=launcher, python_executable=self._python, protocol=spec.protocol
        )
        try:
            if self._catalog.carries(spec, launch, text):
                return "present", f"in {shown}"
            self._catalog.plan_one(
                spec,
                home_dir=str(home),
                project_dir=str(project),
                platform=self._platform,
                launch=launch,
                existing_content=text,
                homes=self._homes(str(home)),
            )
        except HostClientError as exc:
            return "refused", str(exc).replace(str(target), shown)
        except (ValueError, RecursionError):  # the catalogue refuses these itself; held anyway
            return "refused", f"{shown} cannot be parsed; vibey does not rewrite it"
        if self._catalog.names_vibey(spec, text):
            return (
                "foreign",
                f"{shown} has a `vibey` entry that is not the one `vibey connect` writes",
            )
        return "missing", f"no `vibey` entry in {shown}"

    def _read(self, path: Path, shown: str) -> tuple[str | None, str | None]:
        """The file's text (None when there is no file), or why it is not read."""
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        except FileNotFoundError:
            return None, None
        except OSError as exc:
            if exc.errno == errno.ELOOP:
                return None, f"{shown} is a symbolic link; vibey does not read or write through one"
            return None, f"{shown} cannot be read ({exc.strerror})"
        with os.fdopen(fd, "rb") as handle:
            info = os.fstat(handle.fileno())
            if not stat.S_ISREG(info.st_mode):
                return None, f"{shown} is not a regular file; vibey does not read it"
            data = handle.read(self.MAX_BYTES + 1)
        if len(data) > self.MAX_BYTES:
            return None, f"{shown} is larger than {self.MAX_BYTES} bytes; vibey does not read it"
        try:
            return data.decode("utf-8"), None
        except UnicodeDecodeError:
            return None, f"{shown} is not UTF-8 text"

    def _plugin_installed(self, claude: Path) -> bool:
        """Whether Claude Code records `vibey@vibey` (the plugin from the marketplace named
        `vibey`, this repository's root marketplace) as installed, in its own folder."""
        text, _ = self._read(claude / LlmToolingProbe.PLUGIN_RECORD, "")
        if text is None:
            return False
        try:
            record = json.loads(text)
        except (ValueError, RecursionError):
            return False
        plugins = record.get("plugins") if isinstance(record, dict) else None
        return isinstance(plugins, dict) and LlmTooling.PLUGIN_ID in plugins

    def _skill_at(
        self, spec: HostClientSpec, home: Path, project: Path, homes: ClientHomes
    ) -> str | None:
        """Where the skill is: the client's user-level skills folder (`CODEX_HOME` and
        `CLAUDE_CONFIG_DIR` followed), or, for Claude Code, the project's own `.claude/skills`
        (only looked at, never read)."""
        folder = spec.skills_folder(home_dir=str(home), homes=homes)
        if folder is None:
            return None
        places = [Path(folder) / LlmTooling.SKILL_NAME]
        if spec.client_id == "claude_code":
            places.append(project / LlmToolingProbe.PROJECT_SKILLS / LlmTooling.SKILL_NAME)
        for skill in places:
            if self._is(skill / "SKILL.md", Path.is_file):
                return self._shown(skill, home)
        return None

    @staticmethod
    def _is(path: Path, test: Callable[[Path], bool]) -> bool:
        """`test(path)`, False when the path cannot be looked at (`PermissionError` on a folder
        that is not searchable, which `Path.is_dir` raises on Python 3.12 and 3.13)."""
        try:
            return test(path)
        except OSError:
            return False

    def _skill_install(self, skills: Path, home: Path) -> str:
        """How to put the skill vibey ships into Codex's skills folder (`CODEX_HOME` followed)."""
        shipped = self._shipped()
        if shipped is None:
            return LlmToolingProbe.REPOSITORY_SKILL
        # Every path in the line is quoted: it is printed as the exact command to paste, and
        # `CODEX_HOME` may hold a space or `;`. Under home, `~/` stays unquoted so the shell
        # still expands it (review 1 M-3).
        where = (
            f"~/{shlex.quote(str(skills.relative_to(home)))}"
            if skills.is_relative_to(home)
            else shlex.quote(str(skills))
        )
        return f"mkdir -p {where} && cp -R {shlex.quote(str(shipped))} {where}/"

    @staticmethod
    def _shown(path: Path, home: Path) -> str:
        """`path` as a person reads it: `~/...` under the home folder."""
        return f"~/{path.relative_to(home)}" if path.is_relative_to(home) else str(path)
