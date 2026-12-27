# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey doctor`'s isolation section: does the `[isolation]` this folder asks for work here?

At `worktree` (the default) there is nothing to probe and the line says so. At `container` the
section does, in order, what the worker would otherwise find out in the middle of a run, and
stops at the first thing that makes the rest meaningless:

1. the container runtime (docker, or podman) answers;
2. the job image and the gate image are present on this machine;
3. the engine's binary is on the job image's `PATH` (the default engine, `claudeloop`);
4. the egress gate comes up on its `--internal` network (the same `EgressGateLifecycle` the
   worker uses, started and removed again), and
5. a container on that network cannot reach a public address. This is the one that matters:
   it proves that `--internal` blocks the way out on this runtime, which no unit test can.

It reads `vibey.toml` in the working folder, as the other sections do, and it only starts
containers it removes before it returns. A probe that cannot run is `UNKNOWN`, never a pass.
"""

from __future__ import annotations

import asyncio
import functools
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Final

from vibey.application.engine.services.doctor_checks import DoctorChecks
from vibey.cli.engine.services.interfaces.isolation_doctor_interface import IsolationDoctorInterface
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.egress_rule_error import EgressRuleError
from vibey.domain.engine.services.egress_policy import EgressPolicy
from vibey.infrastructure.engine.models.container_network_error import ContainerNetworkError
from vibey.infrastructure.engine.models.docker_cli import DockerCli
from vibey.infrastructure.engine.models.egress_gate_error import EgressGateError
from vibey.infrastructure.engine.services.config_loader import ConfigLoader
from vibey.infrastructure.engine.services.egress_gate_lifecycle import EgressGateLifecycle
from vibey.infrastructure.engine.services.oci_container_executor import OciContainerExecutor


class IsolationDoctor(IsolationDoctorInterface):
    """Declared by `interfaces/isolation_doctor_interface.py::IsolationDoctorInterface`."""

    NAME: Final = "isolation"

    _WIDTH: Final = 26

    _ENGINE_BINARY: Final = "claudeloop"

    _PUBLIC_ADDRESS: Final = "1.1.1.1"

    _BLOCKED: Final = 7

    """The exit code the probe script gives when its connection failed: only this proves the way
out is closed (python missing, or anything else, is not evidence of it)."""

    _PROBE: Final = (
        "import socket,sys\n"
        "try:\n"
        f"    socket.create_connection(('{_PUBLIC_ADDRESS}', 443), 3).close()\n"
        "except OSError:\n"
        f"    sys.exit({_BLOCKED})\n"
    )

    def __init__(
        self,
        *,
        config: Callable[[], Mapping[str, object]] | None = None,
        runner: Callable[[list[str]], object] | None = None,
        runtime: str | None = None,
        gate_wait_seconds: int = 30,
    ) -> None:
        self._config = config or self._folder_config
        self._runner = runner or DockerCli()
        self._runtime = runtime
        self._gate_wait = gate_wait_seconds

    @staticmethod
    def _folder_config() -> Mapping[str, object]:
        return ConfigLoader.load_runtime_config_from_path(Path.cwd() / "vibey.toml")

    def doctor_lines(self) -> tuple[list[str], bool]:
        try:
            return asyncio.run(self._lines())
        except Exception as exc:  # noqa: BLE001 - the section never breaks doctor
            reason = DoctorChecks.cleaned(f"{type(exc).__name__}: {exc}")
            return [
                f"UNKNOWN {IsolationDoctor.NAME:<{IsolationDoctor._WIDTH}} could not check isolation ({reason})"
            ], True

    @staticmethod
    def _say(mark: str, detail: str) -> str:
        return f"{mark} {IsolationDoctor.NAME:<{IsolationDoctor._WIDTH}} {detail}"

    async def _lines(self) -> tuple[list[str], bool]:
        try:
            raw = self._config().get("isolation")
        except ConfigError as exc:
            return [self._say("FAIL", DoctorChecks.cleaned(str(exc), limit=400))], False
        level = raw.get("level", "worktree") if isinstance(raw, Mapping) else "worktree"
        if level == "worktree":
            return [
                self._say("OK", "worktree: sessions run as your user in a git worktree (default)")
            ], True
        if level != "container" or not isinstance(raw, Mapping):
            return [
                self._say("FAIL", f"level {level!r} has no runtime: use worktree or container")
            ], False
        return await self._container(raw)

    async def _container(self, raw: Mapping[str, object]) -> tuple[list[str], bool]:
        image, gate_image = str(raw.get("image", "")), str(raw.get("gate_image", ""))
        try:
            policy = EgressPolicy.parse(list(raw.get("egress") or []))  # type: ignore[call-overload]
        except EgressRuleError as exc:
            return [self._say("FAIL", f"egress: {DoctorChecks.cleaned(str(exc))}")], False
        runtime = self._runtime or OciContainerExecutor.detect_runtime()
        lines: list[str] = []

        async def run(*argv: str) -> tuple[int, str, str]:
            return await self._runner([runtime, *argv])  # type: ignore[misc, no-any-return]

        code, _, err = await run("info")
        if code != 0:
            return [self._say("FAIL", f"{runtime} does not answer: {self._brief(err)}")], False
        lines.append(self._say("OK", f"{runtime} answers"))
        missing = False
        for role, ref in (("job image", image), ("gate image", gate_image)):
            code, _, _ = await run("image", "inspect", ref)
            if code != 0:
                lines.append(
                    self._say("FAIL", f"{role} {ref} is not on this machine: {runtime} pull {ref}")
                )
                missing = True
            else:
                lines.append(self._say("OK", f"{role} {ref} is present"))
        if missing:
            return lines, False
        code, _, _ = await run(
            "run",
            "--rm",
            "--entrypoint",
            "sh",
            image,
            "-c",
            f"command -v {IsolationDoctor._ENGINE_BINARY}",
        )
        if code != 0:
            lines.append(
                self._say(
                    "FAIL",
                    f"{IsolationDoctor._ENGINE_BINARY} is not on the job image's PATH (or the image has no sh)",
                )
            )
            return lines, False
        lines.append(
            self._say("OK", f"{IsolationDoctor._ENGINE_BINARY} is on the job image's PATH")
        )
        return await self._gate(lines, policy, gate_image, runtime)

    async def _gate(
        self, lines: list[str], policy: EgressPolicy, gate_image: str, runtime: str
    ) -> tuple[list[str], bool]:
        gate = EgressGateLifecycle(
            policy,
            image=gate_image,
            runner=self._runner,  # type: ignore[arg-type]
            runtime=runtime,
            wait_seconds=self._gate_wait,
        )
        try:
            try:
                endpoint = await gate.ensure()
            except (EgressGateError, ContainerNetworkError) as exc:
                lines.append(
                    self._say("FAIL", f"the egress gate did not come up: {self._brief(str(exc))}")
                )
                return lines, False
            lines.append(self._say("OK", "the egress gate comes up on an --internal network"))
            code, _, _ = await self._runner(  # type: ignore[misc]
                [
                    runtime, "run", "--rm", "--network", endpoint.network,
                    "--entrypoint", "python3", gate_image, "-c", IsolationDoctor._PROBE,
                ]
            )  # fmt: skip
            if code == IsolationDoctor._BLOCKED:
                lines.append(
                    self._say(
                        "OK", f"a job container cannot reach {IsolationDoctor._PUBLIC_ADDRESS}:443"
                    )
                )
                return lines, True
            if code == 0:
                lines.append(
                    self._say(
                        "FAIL",
                        f"a job container REACHED {IsolationDoctor._PUBLIC_ADDRESS}:443: the network has a route out",
                    )
                )
                return lines, False
            lines.append(self._say("UNKNOWN", f"the outbound probe could not run (exit {code})"))
            return lines, True
        finally:
            await gate.stop()

    @staticmethod
    def _brief(message: str) -> str:
        return DoctorChecks.cleaned(message.strip() or "no detail")

    @classmethod
    @functools.cache
    def isolation_doctor(cls) -> IsolationDoctor:
        return IsolationDoctor()
