# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager, nullcontext
from typing import NoReturn

import typer

from vibey.cli.engine.services.error_catalog import ErrorCatalog
from vibey.cli.engine.services.interfaces.error_catalog_interface import ErrorCatalogInterface
from vibey.cli.engine.services.interfaces.errors_interface import ErrorsInterface
from vibey.domain.engine.models.budget_exceeded import BudgetExceeded
from vibey.domain.engine.models.checkout_held import CheckoutHeld
from vibey.domain.engine.models.escalation_exhausted import EscalationExhausted
from vibey.domain.engine.models.gate_already_answered import GateAlreadyAnswered
from vibey.domain.engine.models.handoff_rejected import HandoffRejected
from vibey.domain.engine.models.illegal_transition_error import IllegalTransitionError
from vibey.domain.engine.models.invalid_phase_error import InvalidPhaseError
from vibey.domain.engine.models.invalid_spec_error import InvalidSpecError
from vibey.domain.engine.models.no_eligible_engine import NoEligibleEngine
from vibey.domain.engine.models.not_reorderable import NotReorderable
from vibey.domain.engine.models.priority_refused import PriorityRefused
from vibey.domain.engine.models.unknown_gate import UnknownGate
from vibey.domain.engine.models.vibey_error import VibeyError


class Errors(ErrorsInterface):
    """Turning exceptions into something an operator can act on.

    Every CLI command runs inside ``asyncio.run(...)``, so an unhandled error
    arrives as a traceback whose most prominent frames are asyncio's. That is the
    worst possible presentation: the interesting line is buried, and a person who
    is not a Python developer has no way to read it.

    ``guard`` renders known errors as one plain sentence plus, where we have one,
    the next thing to try. Unknown errors keep their traceback -- suppressing a
    stack trace we do not understand would trade a confusing message for a silent
    one.
    """

    EXIT_USAGE = 2

    EXIT_BLOCKED = 3

    _FINDING_A_GATE = (
        "`vibey gates` lists every open gate with its id, its prompt, and the exact\n"
        "`vibey answer` command that answers it."
    )

    _NEXT_STEP: dict[type[BaseException], str] = {
        NoEligibleEngine: (
            "Every engine is excluded, circuit-open, or missing a required capability.\n"
            "Run `vibey engines` to see why, or `vibey doctor` to check installs and auth."
        ),
        BudgetExceeded: (
            "A tripped cap parks a budget_exhausted gate rather than spending more.\n"
            'Raise it with `vibey answer GATE_ID --raw {"max_dollars": 25}`, quoted\n'
            'for your shell, or "max_turns" for the turn cap; `vibey cost` shows\n'
            "where the spend went.\n" + _FINDING_A_GATE
        ),
        EscalationExhausted: (
            "The work item failed at every rung of the effort ladder and parked a\n"
            "human gate. Answer it with `vibey answer GATE_ID`.\n" + _FINDING_A_GATE
        ),
        HandoffRejected: (
            "The no-loss gate refused the handoff, so nothing was lost -- the run is\n"
            "parked on a human gate instead, whose prompt says what could not be\n"
            "carried over. Answer it with `vibey answer GATE_ID`.\n" + _FINDING_A_GATE
        ),
        IllegalTransitionError: (
            "The project is not in a phase this command applies to. `vibey status`\n"
            "shows the current phase."
        ),
        InvalidSpecError: "Run `vibey design` to finish the spec before building.",
        InvalidPhaseError: "This looks like a bug in vibey rather than your project.",
        PriorityRefused: (
            "Nothing moved, and the refusal is on the ledger:\n"
            "  vibey ledger search --kind JobPriorityRefused\n"
            "The operator is the account that owns the project's own vibey.toml. An\n"
            "automation is admitted by naming it in that file's `[queue.priority] sources`,\n"
            "in a reviewed change, and running it as that account (ADR-0054)."
        ),
        NotReorderable: "Nothing moved. `vibey queue list` shows the jobs that can still be moved.",
        GateAlreadyAnswered: (
            "A gate is answered once, and the first answer stands. The answer that landed\n"
            "is on the ledger:\n"
            "  vibey ledger search --kind GateAnswered\n"
            "To retry an answer safely, give it a --request-id: the same id with the same\n"
            "answer is a no-op once it has landed."
        ),
        UnknownGate: _FINDING_A_GATE,
        CheckoutHeld: (
            "Nothing was created. If the project holding the checkout should stop,\n"
            "`vibey abandon PROJECT_ID --reason TEXT` lets the checkout go; otherwise\n"
            "start the new project in another checkout with --repo. `vibey projects --json`\n"
            "lists every project with its checkout and phase."
        ),
    }

    @staticmethod
    def _shipped_catalog() -> ErrorCatalogInterface | None:
        """The shipped error codes, or None if they cannot be read.

        Reporting an error must never raise another one: a catalog that fails to load is a
        packaging defect, and tests/cli/test_error_codes_are_complete.py is what catches it. The
        error itself still prints, just without its code.
        """
        try:
            return ErrorCatalog.shipped()
        except (OSError, ValueError):
            return None

    @staticmethod
    def render(exc: VibeyError, catalog: ErrorCatalogInterface | None = None) -> str:
        lines = [f"Error: {exc}"]
        hint = Errors._NEXT_STEP.get(type(exc))
        if hint:
            lines += ["", hint]
        entry = (catalog or Errors._shipped_catalog() or ErrorCatalog([])).entry_for(type(exc))
        if entry is not None and entry.code:
            lines += ["", f"({entry.code}: run `vibey explain {entry.code}`)"]
        return "\n".join(lines)

    @staticmethod
    def guarded(*, traceback: bool) -> AbstractContextManager[None]:
        """`guard()`, or nothing at all when the caller asked to see the Python traceback."""
        return nullcontext() if traceback else Errors.guard()

    @staticmethod
    def fail(exc: VibeyError) -> NoReturn:
        typer.echo(Errors.render(exc), err=True)
        raise typer.Exit(code=Errors.EXIT_BLOCKED)

    @staticmethod
    @contextmanager
    def guard() -> Iterator[None]:
        """Render VibeyError as a message; let anything else keep its traceback."""
        try:
            yield
        except VibeyError as exc:
            Errors.fail(exc)
        except KeyboardInterrupt:
            # Ctrl-C is a decision, not a failure. 130 is what a shell expects.
            typer.echo("Interrupted.", err=True)
            raise typer.Exit(code=130) from None
        except BrokenPipeError:
            # `vibey ledger | head` closes the pipe early; that is the reader being
            # done, not a failure, so exit 0.
            #
            # Deliberately no stream surgery here. Redirecting or closing stdout to
            # suppress Python's "Exception ignored in: <_io.TextIOWrapper ...>"
            # shutdown message is a process-global side effect, and this context
            # manager wraps individual commands. If that message ever becomes worth
            # silencing, it belongs at the process entry point.
            raise typer.Exit(code=0) from None
