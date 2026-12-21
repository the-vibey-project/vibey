# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""descriptor + effort + isolation -> command line. The only place a
RunSpec's abstract intent becomes a concrete argv for a specific vendor
binary -- and, as a template, for a caller that launches the runner itself."""

from __future__ import annotations

import functools
from typing import Final

from vibey.application.engine.contracts.run_spec import RunSpec
from vibey.domain.engine.services.engine_descriptor import EngineDescriptor
from vibey.infrastructure.engine.services.interfaces.run_argv_template_interface import (
    RunArgvTemplateInterface,
)


class RunArgvTemplate(RunArgvTemplateInterface):
    """`build_argv`'s `run` command line with its per-run values left as placeholders, for a
    caller that starts a runner itself, through `vibey loops`.

    It makes `build_argv`'s per-engine choices, and carries the descriptor's `launch_flags`
    (the flags every new lane is given, #1666) as plain arguments: `{plan_flag?}` is there only when the
    descriptor has a plan flag (the caller puts that flag in its place), and the `--cwd`
    pair only when the runner takes one. `{effort_argv...}` stands for the chosen effort's
    argv, which may be empty. Isolation flags are not in it: at worktree isolation, where a
    run in the caller's own checkout is, no descriptor has any.
    """

    BINARY: Final = "{binary}"

    PLAN_FLAG: Final = "{plan_flag?}"

    PLAN: Final = "{plan}"

    RUN_ID: Final = "{run_id}"

    EFFORT_ARGV: Final = "{effort_argv...}"

    CWD: Final = "{cwd}"

    def template(self, descriptor: EngineDescriptor) -> tuple[str, ...]:
        argv = [RunArgvTemplate.BINARY, "run"]
        if descriptor.plan_flag is not None:
            argv.append(RunArgvTemplate.PLAN_FLAG)
        argv.extend(
            [
                RunArgvTemplate.PLAN,
                "--run-id",
                RunArgvTemplate.RUN_ID,
                *descriptor.launch_flags,
                RunArgvTemplate.EFFORT_ARGV,
            ]
        )
        if descriptor.supports_cwd_flag:
            argv.extend(["--cwd", RunArgvTemplate.CWD])
        return tuple(argv)

    @classmethod
    @functools.cache
    def run_argv_template(cls) -> RunArgvTemplate:
        return RunArgvTemplate()

    @staticmethod
    def build_argv(descriptor: EngineDescriptor, spec: RunSpec) -> tuple[str, ...]:
        verb = "resume" if spec.session_id is not None else "run"

        argv: list[str] = [descriptor.binary, verb]
        if spec.session_id is not None:
            argv.append(spec.session_id)
            if descriptor.resume_run_id_flag is not None:
                argv.extend([descriptor.resume_run_id_flag, str(spec.run_id)])
        else:
            plan_path = spec.worktree_path / ".vibey" / "plans" / f"{spec.run_id}.md"
            if descriptor.plan_flag is not None:
                argv.append(descriptor.plan_flag)
            argv.append(str(plan_path))
            argv.extend(["--run-id", str(spec.run_id)])
            # A new session is where the lane's capabilities are set; a resumed one keeps the
            # resources its run directory already holds.
            argv.extend(descriptor.launch_flags)
            if spec.capabilities_file is not None:
                # The run's locked snapshot (SP-LOOPS Phase 4, R1). A runner that takes no
                # document is refused it rather than run without it: never dropped silently.
                if descriptor.capabilities_flag is None:
                    raise ValueError(
                        f"{descriptor.engine_id.value} takes no capability document, but the run "
                        f"was given {spec.capabilities_file}"
                    )
                argv.extend([descriptor.capabilities_flag, str(spec.capabilities_file)])

        argv.extend(descriptor.invoke(spec.effort).argv)
        argv.extend(descriptor.isolation_flags.get(spec.isolation, ()))
        if descriptor.supports_cwd_flag:
            argv.extend(["--cwd", str(spec.worktree_path)])

        return tuple(argv)
