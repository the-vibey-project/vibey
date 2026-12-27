# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.domain.claudeloop.models.log_plan import LogPlan
from vibey.domain.claudeloop.models.verbosity import Verbosity
from vibey.domain.claudeloop.services.interfaces.verbosity_support_interface import (
    VerbositySupportInterface,
)


class VerbositySupport(VerbositySupportInterface):
    """Resolving how loud the process should be, from CLI flags.

    Pure: no logging library, no I/O. The ladder is a domain decision because it
    has to mean the same thing everywhere -- an operator who learns `-vv` on one
    runner should not get something different from the next one.
    """

    VALID_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")

    @staticmethod
    def parse_verbosity(*, verbose: int = 0, quiet: bool = False) -> Verbosity:
        if quiet and verbose:
            raise ValueError("--quiet and --verbose are mutually exclusive")
        if quiet:
            return Verbosity.QUIET
        return Verbosity(min(verbose, int(Verbosity.FIREHOSE)))

    @staticmethod
    def resolve_log_plan(
        *,
        verbose: int = 0,
        quiet: bool = False,
        log_level: str | None = None,
    ) -> LogPlan:
        """Turn CLI flags into a logging plan.

        An explicit ``--log-level`` always wins over the ``-v`` count: if someone
        names a level, honouring it is less surprising than silently overriding it
        with a count they may have set in an alias. The count still widens scope,
        so ``--log-level WARNING -vvv`` is a legitimate way to ask for warnings
        from everything.
        """
        verbosity = VerbositySupport.parse_verbosity(verbose=verbose, quiet=quiet)
        if log_level is not None:
            candidate = log_level.strip().upper()
            if candidate not in VerbositySupport.VALID_LEVELS:
                raise ValueError(
                    f"invalid log level {log_level!r}; expected one of {', '.join(VerbositySupport.VALID_LEVELS)}"
                )
            level = candidate
        elif verbosity is Verbosity.QUIET:
            level = "WARNING"
        elif verbosity is Verbosity.NORMAL:
            level = "INFO"
        else:
            level = "DEBUG"
        return LogPlan(
            level=level,
            include_third_party=verbosity >= Verbosity.TRACE,
            include_payloads=verbosity >= Verbosity.FIREHOSE,
        )
