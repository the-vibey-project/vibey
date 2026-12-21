# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Pure Codex CLI argv construction — list building only, no subprocess."""

from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.codexloop.models.approval_policy import ApprovalPolicy
from vibey.domain.codexloop.models.effort import Effort
from vibey.domain.codexloop.models.sandbox_mode import SandboxMode
from vibey.domain.codexloop.services.approval import Approval
from vibey.infrastructure.codexloop.services.interfaces.exec_opts_interface import ExecOptsInterface


@dataclass(frozen=True, slots=True)
class ExecOpts(ExecOptsInterface):
    """Options for ``codex exec`` / ``codex exec resume`` argv construction."""

    PROBE_PROMPT = "reply with the single word OK"

    @staticmethod
    def _quote_c_value(value: str) -> str:
        """Wrap ``value`` in double quotes, escaping any internal quotes."""
        return '"' + value.replace('"', '\\"') + '"'

    @staticmethod
    def _c_override(key: str, value: str) -> list[str]:
        return ["-c", f"{key}={ExecOpts._quote_c_value(value)}"]

    @staticmethod
    def _c_bool_override(key: str, value: bool) -> list[str]:
        return ["-c", f"{key}={'true' if value else 'false'}"]

    prompt: str
    model: str | None = None
    effort: Effort | None = None
    approval: ApprovalPolicy = Approval.DEFAULT_APPROVAL
    sandbox: SandboxMode = Approval.DEFAULT_SANDBOX
    add_dirs: tuple[str, ...] = ()
    network_access: bool = False
    output_schema: str | None = None
    output_last_message: str | None = None
    skip_git_repo_check: bool = False

    @staticmethod
    def _shared_flags(opts: ExecOpts) -> list[str]:
        """Flags common to exec and resume (after ``--json``)."""
        argv: list[str] = []
        if opts.model is not None:
            argv.extend(["--model", opts.model])
        argv.extend(ExecOpts._c_override("approval_policy", opts.approval.value))
        argv.extend(ExecOpts._c_override("sandbox_mode", opts.sandbox.value))
        argv.extend(
            ExecOpts._c_bool_override("sandbox_workspace_write.network_access", opts.network_access)
        )
        if opts.effort is not None:
            argv.extend(ExecOpts._c_override("model_reasoning_effort", opts.effort.value))
        for directory in opts.add_dirs:
            argv.extend(["--add-dir", directory])
        if opts.output_schema is not None:
            argv.extend(["--output-schema", opts.output_schema])
        if opts.output_last_message is not None:
            argv.extend(["--output-last-message", opts.output_last_message])
        if opts.skip_git_repo_check:
            argv.append("--skip-git-repo-check")
        return argv

    @staticmethod
    def build_exec_argv(opts: ExecOpts) -> list[str]:
        """Build ``codex exec … -- <prompt>``."""
        argv: list[str] = ["codex", "exec", "--json"]
        argv.extend(ExecOpts._shared_flags(opts))
        argv.extend(["--", opts.prompt])
        return argv

    @staticmethod
    def build_resume_argv(thread_id: str | None, opts: ExecOpts) -> list[str]:
        """Build ``codex exec resume <id|--last> … -- <prompt>``.

        Policy is always expressed via ``-c`` overrides — never a bare ``--sandbox``.
        """
        argv: list[str] = ["codex", "exec", "resume"]
        if thread_id is None:
            argv.append("--last")
        else:
            argv.append(thread_id)
        argv.append("--json")
        argv.extend(ExecOpts._shared_flags(opts))
        argv.extend(["--", opts.prompt])
        return argv

    @staticmethod
    def build_probe_argv(opts: ExecOpts) -> list[str]:
        """Build the capacity-probe argv (ephemeral, read-only, fixed prompt).

        ``opts`` is accepted for API symmetry with exec/resume; probe policy and
        prompt are fixed and do not vary with ``opts``.
        """
        _ = opts
        return [
            "codex",
            "exec",
            "--json",
            "--ephemeral",
            *ExecOpts._c_override("approval_policy", ApprovalPolicy.NEVER.value),
            *ExecOpts._c_override("sandbox_mode", SandboxMode.READ_ONLY.value),
            "--",
            ExecOpts.PROBE_PROMPT,
        ]
