# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from vibey.application.engine.models.worker import Worker
from vibey.application.engine.services.bus_dead_letter_handler import BusDeadLetterHandler
from vibey.application.engine.services.design_research_handler import DesignResearchHandler
from vibey.application.engine.services.media_handler import MediaHandler
from vibey.application.engine.services.media_review_handler import MediaReviewHandler
from vibey.cli.engine.services.flag_answer import FlagAnswer
from vibey.cli.engine.services.interfaces.gate_answers_interface import GateAnswersInterface
from vibey.cli.engine.services.option_answer import OptionAnswer
from vibey.cli.engine.services.raw_answer import RawAnswer
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.repair_convergence import RepairConvergence

if TYPE_CHECKING:
    from vibey.cli.engine.services.gate_answer_commands import GateAnswerCommands
    from vibey.cli.engine.services.interfaces.answer_rule_interface import AnswerRuleInterface


class GateAnswers(GateAnswersInterface):
    """How each kind of gate is answered -- declared once, here.

    `vibey gates` prints beside every open gate the exact `vibey answer` command that answers
    it (`answer_with`), so nobody learns the answer shapes from the source. The shapes are the
    ones `vibey answer` documents and each gate's own handler reads:

    * the DESIGN interview takes `--defaults`: every question's default;
    * a review takes `--verdict`, and a deployment or triage gate `--choice`, each with one of
      the gate's own options -- its declared default, else its first;
    * a grant takes `--raw` naming a new bound, `{"max_dollars": N}`. `N` stays a placeholder
      because how much more money, or how many more tries, is a person's judgement, never a
      number this command picks for them;
    * a gate that retries on any answer takes `--raw '{}'`, the answer vibey's own prompts give;
    * a gate whose answer nothing reads, and every kind this table does not know, takes
      `--raw '<json>'`: the person writes the answer.

    A placeholder is not valid JSON, so a command pasted without filling it in is refused by
    `vibey answer`, never sent. Every word is shell-quoted: printed unquoted, a command such as
    `--verdict accept|changes` would pipe -- and still run its `accept` half.

    `tests/cli/test_gate_answers.py` fails when a gate kind is raised anywhere in `src/vibey`
    without an entry here, or an entry outlives the kind it answers.
    """

    GRANT_PLACEHOLDER: Final = "N"

    """Where a grant's new bound goes. Not a JSON value, so it cannot be sent by accident."""

    FREE_FORM_PLACEHOLDER: Final = "<json>"

    """Where a free-form answer goes. Not JSON either, for the same reason."""

    @classmethod
    @functools.cache
    def free_form(cls) -> RawAnswer:
        return RawAnswer(
            GateAnswers.FREE_FORM_PLACEHOLDER,
            fill_in=f"{GateAnswers.FREE_FORM_PLACEHOLDER} with a JSON object that answers the prompt",
        )

    """The answer to a gate nothing reads an answer from, and to any kind not in the table."""

    @classmethod
    @functools.cache
    def defaults(cls) -> FlagAnswer:
        return FlagAnswer("--defaults")

    @classmethod
    @functools.cache
    def verdict(cls) -> OptionAnswer:
        return OptionAnswer("--verdict", fallback=GateAnswers.free_form())

    @classmethod
    @functools.cache
    def choice(cls) -> OptionAnswer:
        return OptionAnswer("--choice", fallback=GateAnswers.free_form())

    @classmethod
    @functools.cache
    def any_answer(cls) -> RawAnswer:
        return RawAnswer("{}")

    @classmethod
    @functools.cache
    def answer_rules(cls) -> MappingProxyType[str, AnswerRuleInterface]:
        from vibey.cli.engine.services.grant_answer import GrantAnswer

        return MappingProxyType(
            {
                # The DESIGN interview (design_handler). Question keys are model-minted per run, so
                # `--defaults` is the one answer that needs none; explicit pairs may be added.
                "question": GateAnswers.defaults(),
                # Read as {"verdict": ...}: REVIEW (review_collect_handler) and the Phase 6 demo
                # (deploy_review_handler).
                "approval": GateAnswers.verdict(),
                "deploy_demo_review": GateAnswers.verdict(),
                # Read as {"choice": ...}: the deployment opt-in after REVIEW
                # (review_deployment_choice_handler), the Phase 4 interview (deploy_design_handler),
                # the Phase 6 triage (deploy_review_handler), and a dead-lettered message
                # (bus_dead_letter_handler).
                "choice": GateAnswers.choice(),
                "deploy_interview": GateAnswers.choice(),
                "deploy_failure_triage": GateAnswers.choice(),
                # A cancel that found resources and no matching consent (deploy_cancel_handler).
                "deploy_cancel_unreleased": GateAnswers.choice(),
                # A rollback with nothing to return to, or without consent for it
                # (deploy_rollback_handler).
                "deploy_rollback_no_target": GateAnswers.choice(),
                "deploy_rollback_needs_consent": GateAnswers.choice(),
                # The last step of a delivered project (review_publish_handler): `accept_defaults`
                # publishes what the prompt shows, `skip` finishes locally, `custom` changes fields
                # (--raw). Its declared default is `skip`, so that is what is suggested.
                "publish_interview": GateAnswers.choice(),
                BusDeadLetterHandler.BUS_DEAD_LETTER_GATE_KIND: GateAnswers.choice(),
                # A defect (worker, in place of a grant): `requeue` once a fix has landed, or
                # `abandon`. Its options are printed first-first, so the suggestion is `requeue`.
                Job.DEFECT_GATE_KIND: GateAnswers.choice(),
                # A gate command that never started (BUILD, REVIEW): `requeue` once the program
                # is there, or `abandon`.
                Job.UNSTARTABLE_GATE_KIND: GateAnswers.choice(),
                # An unreadable model reply (worker): `requeue` to ask again, or `abandon`.
                Job.UNREADABLE_REPLY_GATE_KIND: GateAnswers.choice(),
                # Spec consent (deploy_acceptance_handler). Its declared default is `reject`, and
                # that is what is printed: accepting also takes explicit mutation consent, which no
                # flag sends and this command never suggests (docs/reference/cli.md, `vibey gates`).
                "deploy_acceptance": GateAnswers.choice(),
                # Grants, under the key the raising handler reads.
                "budget_exhausted": GrantAnswer("max_dollars"),  # build_implement_handler
                Job.ESCALATION_EXHAUSTED_GATE_KIND: GrantAnswer(
                    Worker.ATTEMPTS_GRANT_KEY
                ),  # build_implement_handler
                Job.ATTEMPTS_EXHAUSTED_GATE_KIND: GrantAnswer(Worker.ATTEMPTS_GRANT_KEY),  # worker
                "verify_repair_exhausted": GrantAnswer("max_rounds"),  # build_verify_handler
                "integrate_repair_exhausted": GrantAnswer("max_rounds"),  # build_integrate_handler
                # Any answer retries: the fix happens outside vibey, and answering says it did.
                Job.DELIVERY_EXHAUSTED_GATE_KIND: GateAnswers.any_answer(),  # queue_reaper
                DesignResearchHandler.RESEARCH_EVIDENCE_GATE_KIND: GateAnswers.any_answer(),  # design_research_handler
                "engine_misconfigured": GateAnswers.any_answer(),  # build_engine_run
                "ultra_needs_cap": GateAnswers.any_answer(),  # build_implement_handler, after a cap or no-cap
                # media_handler: a paid or hosted provider is the only candidate and the project has
                # not declared it (or none is reachable). Declaring it in [media.providers] happens in
                # the repository, not here; any answer says it was done and re-queues the asset.
                MediaHandler.NO_PROVIDER_GATE_KIND: GateAnswers.any_answer(),
                # media_review_handler: a person decides each generated asset (accept, waive or
                # regenerate with feedback) or rejects the visual direction. What to decide is their
                # judgement, so the answer is free-form; the prompt shows the shape.
                MediaReviewHandler.REVIEW_GATE_KIND: GateAnswers.free_form(),
                # build_verify_handler and build_integrate_handler, when repairs stop changing the
                # failure: look at the environment, then any answer resumes with a fresh count.
                RepairConvergence.REPAIR_NOT_CONVERGING_GATE_KIND: GateAnswers.any_answer(),
                # build_implement_handler and build_integrate_handler, after the branch is moved aside
                Job.FOREIGN_BRANCH_GATE_KIND: GateAnswers.any_answer(),
                # build_plan_review_handler, under `[build] review_plan`: `build` starts it.
                Job.PLAN_REVIEW_GATE_KIND: GateAnswers.choice(),
                # worker: the cause is fixed outside vibey; any answer retries.
                Job.NO_USABLE_ENGINE_GATE_KIND: GateAnswers.any_answer(),
                # Nothing reads these answers (wind_down): answering re-queues a job that parks
                # again unless something outside vibey changed, so the person writes the answer.
                "handoff_gate_failed": GateAnswers.free_form(),
                "too_many_wind_downs": GateAnswers.free_form(),
                # engine_failover_coordinator / engine_failover_prober (ADR-0070): the no-loss gate
                # ended in HUMAN on a failover or a handback. Nothing reads the answer; the person
                # fixes what the gate named outside vibey, and answering lets the next claim retry.
                "failover_gate_failed": GateAnswers.free_form(),
                "handback_gate_failed": GateAnswers.free_form(),
                # build_implement_handler: a handed-off run cannot be given its predecessor's inputs.
                # The fix (add the input again, fix [inputs]) happens outside; answering retries.
                Job.HANDOFF_INPUTS_GATE_KIND: GateAnswers.free_form(),
                # build_implement_handler: a run's capability snapshot cannot be resolved (SP-LOOPS
                # Phase 4, R9). The fix (`vibey loops marketplace update NAME`, the person's [loops])
                # happens outside; nothing reads the answer, which retries.
                Job.LOOP_CAPABILITIES_GATE_KIND: GateAnswers.any_answer(),
            }
        )

    """Every gate kind vibey raises today, and how it is answered."""

    @classmethod
    @functools.cache
    def gate_answers(cls) -> GateAnswerCommands:
        from vibey.cli.engine.services.gate_answer_commands import GateAnswerCommands

        return GateAnswerCommands()

    """The renderer `vibey gates` uses. Annotated with the interface so `mypy --strict` checks
the class against its declared seam."""
