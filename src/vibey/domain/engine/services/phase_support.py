# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Sequence
from typing import Final, Literal

from vibey.domain.engine.contracts.transition_request import TransitionRequest
from vibey.domain.engine.models.ambiguity import Ambiguity
from vibey.domain.engine.models.denied import Denied
from vibey.domain.engine.models.deployment_decision import DeploymentDecision
from vibey.domain.engine.models.finding_ref import FindingRef
from vibey.domain.engine.models.invalid_phase_error import InvalidPhaseError
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.phase_state import PhaseState
from vibey.domain.engine.models.transition_evidence import TransitionEvidence
from vibey.domain.engine.models.unrecognized_phase import UnrecognizedPhase
from vibey.domain.engine.models.user_verdict import UserVerdict
from vibey.domain.engine.models.visual_decision import VisualDecision
from vibey.domain.engine.services.interfaces.phase_support_interface import PhaseSupportInterface
from vibey.domain.engine.services.interfaces.stored_value_parser_interface import (
    StoredValueParserInterface,
)
from vibey.domain.engine.services.stored_value_parser import StoredValueParser

type StoredPhase = Phase | UnrecognizedPhase


class PhaseSupport(PhaseSupportInterface):
    """The phase machine: legal transitions, guards, and the review loop-back
    routing decision from ADR-0010 and ADR-0013/ADR-0014."""

    """What a stored phase reads as: a member this vibey knows, or the text of one it
does not. Narrow with `isinstance(phase, Phase)` before using `name` or a
`Mapping[Phase, ...]` key, or before writing it anywhere."""

    PHASE_PARSER: Final[StoredValueParserInterface[Phase, UnrecognizedPhase]] = StoredValueParser(
        Phase, UnrecognizedPhase
    )

    """The parser every reader of a `phase` column shares. Stateless."""

    TERMINAL: frozenset[Phase] = frozenset({Phase.DONE, Phase.ABANDONED})

    INTERACTIVE: frozenset[Phase] = frozenset(
        {
            Phase.DESIGN,
            Phase.VISUAL_DESIGN,
            Phase.REVIEW,
            Phase.DEPLOY_DESIGN,
            Phase.DEPLOY_REVIEW,
        }
    )

    _EDGES: dict[Phase, frozenset[Phase]] = {
        # A project can stall before DESIGN (a dispatch whose interview never started), and
        # the operator must be able to end it like any other: every non-terminal phase has
        # an edge to ABANDONED.
        # REVIEW and DEPLOY from here are projects over existing code (ADR-0146).
        Phase.INTAKE: frozenset({Phase.DESIGN, Phase.REVIEW, Phase.DEPLOY, Phase.ABANDONED}),
        Phase.DESIGN: frozenset({Phase.BUILD, Phase.VISUAL_DESIGN, Phase.ABANDONED}),
        Phase.VISUAL_DESIGN: frozenset({Phase.BUILD, Phase.DESIGN, Phase.ABANDONED}),
        Phase.BUILD: frozenset({Phase.REVIEW, Phase.DESIGN, Phase.ABANDONED}),
        Phase.REVIEW: frozenset(
            {
                Phase.DONE,
                Phase.DESIGN,
                Phase.BUILD,
                Phase.DEPLOY_DESIGN,
                Phase.DEPLOY,
                Phase.ABANDONED,
            }
        ),
        Phase.DEPLOY: frozenset({Phase.DONE, Phase.REVIEW, Phase.DEPLOY_DESIGN, Phase.ABANDONED}),
        Phase.DEPLOY_DESIGN: frozenset(
            {Phase.DEPLOY_EXECUTE, Phase.DEPLOY_DESIGN, Phase.ABANDONED}
        ),
        Phase.DEPLOY_EXECUTE: frozenset(
            {Phase.DEPLOY_REVIEW, Phase.DEPLOY_EXECUTE, Phase.ABANDONED}
        ),
        Phase.DEPLOY_REVIEW: frozenset(
            {
                Phase.DONE,
                Phase.DEPLOY_DESIGN,
                Phase.DEPLOY_EXECUTE,
                Phase.DESIGN,
                Phase.BUILD,
                Phase.REVIEW,
                Phase.ABANDONED,
            }
        ),
        Phase.DONE: frozenset({Phase.DEPLOY, Phase.DEPLOY_DESIGN}),
        Phase.ABANDONED: frozenset(),
    }

    Allowed = Literal["allowed"]

    ALLOWED: Allowed = "allowed"

    TransitionOutcome = Allowed | Denied

    @staticmethod
    def _guard_design_common(evidence: TransitionEvidence) -> list[str]:
        violations = []
        if evidence.acceptance_criteria < 1:
            violations.append("at least one acceptance criterion is required")
        if evidence.open_blocking_questions > 0:
            violations.append(f"{evidence.open_blocking_questions} blocking question(s) still open")
        if evidence.unsettled_design_jobs > 0:
            violations.append(
                f"{evidence.unsettled_design_jobs} design job(s) still unsettled; research, "
                "synthesis and spec must finish before the design can be accepted"
            )
        if evidence.unmapped_criteria:
            violations.append(
                f"{len(evidence.unmapped_criteria)} acceptance criterion/criteria unmapped"
            )
        if evidence.user_verdict is not UserVerdict.ACCEPT:
            violations.append("design has not been accepted by the user")
        return violations

    @staticmethod
    def _guard_design_to_build(evidence: TransitionEvidence) -> tuple[str, ...]:
        violations = PhaseSupport._guard_design_common(evidence)
        if evidence.visual_decision is not VisualDecision.DECLINED:
            violations.append(
                "design -> build requires an explicit visual-design decline "
                "(opt-in must route through visual_design first)"
            )
        return tuple(violations)

    @staticmethod
    def _guard_design_to_visual_design(evidence: TransitionEvidence) -> tuple[str, ...]:
        violations = PhaseSupport._guard_design_common(evidence)
        if evidence.visual_decision is not VisualDecision.OPTED_IN:
            violations.append("design -> visual_design requires an explicit visual-design opt-in")
        return tuple(violations)

    @staticmethod
    def _guard_visual_design_to_build(evidence: TransitionEvidence) -> tuple[str, ...]:
        violations = []
        if evidence.visual_decision not in (VisualDecision.ACCEPTED, VisualDecision.WAIVED):
            violations.append(
                "visual_design -> build requires the visual plan to be accepted or explicitly waived"
            )
        if not evidence.visual_inventory_complete:
            violations.append(
                "visual_design -> build requires a complete screen/state inventory "
                "(build cannot consume an incomplete or unreviewed visual plan)"
            )
        # An explicit waiver covers every asset: the person chose to go on without them. Only an
        # acceptance claims the assets were reviewed, so only it needs them all accepted or waived.
        if (
            evidence.visual_decision is VisualDecision.ACCEPTED
            and evidence.visual_assets_unresolved
        ):
            violations.append(
                f"visual_design -> build requires every asset accepted or waived: "
                f"{'; '.join(evidence.visual_assets_unresolved)}"
            )
        return tuple(violations)

    @staticmethod
    def _guard_visual_design_to_design(evidence: TransitionEvidence) -> tuple[str, ...]:
        if not evidence.visual_direction_rejected:
            return ("visual_design -> design requires the visual direction to have been rejected",)
        return ()

    @staticmethod
    def _guard_build_to_review(evidence: TransitionEvidence) -> tuple[str, ...]:
        violations = []
        if evidence.work_items_total == 0:
            violations.append("no work items to review")
        elif evidence.work_items_settled < evidence.work_items_total:
            remaining = evidence.work_items_total - evidence.work_items_settled
            violations.append(f"{remaining} work item(s) not yet integrated or waived")
        if not evidence.integration_green:
            violations.append("integration branch is not green")
        if evidence.criteria_with_passing_tests < evidence.acceptance_criteria:
            gap = evidence.acceptance_criteria - evidence.criteria_with_passing_tests
            violations.append(f"{gap} acceptance criterion/criteria without a passing test")
        if not evidence.build_savepoint_exists:
            violations.append("no build savepoint exists at the integration head")
        return tuple(violations)

    @staticmethod
    def _guard_build_to_design(evidence: TransitionEvidence) -> tuple[str, ...]:
        if evidence.blocked_on_ambiguity < 1:
            return ("BUILD -> DESIGN requires at least 1 item blocked on ambiguity",)
        return ()

    @staticmethod
    def _guard_review_to_done(evidence: TransitionEvidence) -> tuple[str, ...]:
        if evidence.open_findings:
            return (f"{len(evidence.open_findings)} finding(s) still open",)
        if evidence.user_verdict is not UserVerdict.ACCEPT:
            return ("user has not accepted the review",)
        return ()

    @staticmethod
    def _guard_done_to_deploy(evidence: TransitionEvidence) -> tuple[str, ...]:
        if evidence.deployment_decision is not DeploymentDecision.OPTED_IN:
            return ("DEPLOY requires explicit deployment opt-in",)
        return ()

    @staticmethod
    def _guard_done_to_deploy_design(evidence: TransitionEvidence) -> tuple[str, ...]:
        if evidence.deployment_decision is not DeploymentDecision.OPTED_IN:
            return ("DEPLOY_DESIGN requires explicit deployment opt-in",)
        return ()

    @staticmethod
    def _guard_review_to_deploy_design(evidence: TransitionEvidence) -> tuple[str, ...]:
        if evidence.deployment_decision is not DeploymentDecision.OPTED_IN:
            return ("DEPLOY_DESIGN requires explicit deployment opt-in",)
        return ()

    @staticmethod
    def _guard_deploy_design_to_deploy_execute(evidence: TransitionEvidence) -> tuple[str, ...]:
        violations = []
        if not evidence.deployment_spec_accepted:
            violations.append("deployment specification has not been accepted")
        if not evidence.deployment_consent_recorded:
            violations.append("deployment consent has not been recorded")
        return tuple(violations)

    @staticmethod
    def _guard_deploy_execute_to_deploy_review(evidence: TransitionEvidence) -> tuple[str, ...]:
        if not (evidence.deployment_verified or evidence.deployment_requires_user_input):
            return (
                "DEPLOY_EXECUTE -> DEPLOY_REVIEW requires verified deployment or "
                "classified user-input needed",
            )
        return ()

    @staticmethod
    def _guard_deploy_review_to_done(evidence: TransitionEvidence) -> tuple[str, ...]:
        if not evidence.deployment_demo_accepted:
            return ("DEPLOY_REVIEW -> DONE requires deployment demo to be accepted",)
        return ()

    @staticmethod
    def _guard_intake_to_review(evidence: TransitionEvidence) -> tuple[str, ...]:
        if not evidence.existing_code:
            return ("INTAKE -> REVIEW requires code that already exists",)
        return ()

    _GUARDS = {
        (Phase.INTAKE, Phase.REVIEW): _guard_intake_to_review,
        (Phase.DESIGN, Phase.BUILD): _guard_design_to_build,
        (Phase.DESIGN, Phase.VISUAL_DESIGN): _guard_design_to_visual_design,
        (Phase.VISUAL_DESIGN, Phase.BUILD): _guard_visual_design_to_build,
        (Phase.VISUAL_DESIGN, Phase.DESIGN): _guard_visual_design_to_design,
        (Phase.BUILD, Phase.REVIEW): _guard_build_to_review,
        (Phase.BUILD, Phase.DESIGN): _guard_build_to_design,
        (Phase.REVIEW, Phase.DONE): _guard_review_to_done,
        (Phase.REVIEW, Phase.DEPLOY_DESIGN): _guard_review_to_deploy_design,
        (Phase.INTAKE, Phase.DEPLOY): _guard_done_to_deploy,
        (Phase.DONE, Phase.DEPLOY): _guard_done_to_deploy,
        (Phase.DONE, Phase.DEPLOY_DESIGN): _guard_done_to_deploy_design,
        (Phase.DEPLOY_DESIGN, Phase.DEPLOY_EXECUTE): _guard_deploy_design_to_deploy_execute,
        (Phase.DEPLOY_EXECUTE, Phase.DEPLOY_REVIEW): _guard_deploy_execute_to_deploy_review,
        (Phase.DEPLOY_REVIEW, Phase.DONE): _guard_deploy_review_to_done,
    }

    @staticmethod
    def evaluate_transition(
        state: PhaseState, request: TransitionRequest
    ) -> PhaseSupport.TransitionOutcome:
        if not isinstance(state.phase, Phase):
            # A phase a newer vibey added (vibey#287): this machine has no edges out of
            # it, and guessing one would be a misroute. A newer vibey moves it on.
            return Denied(
                (
                    f"{state.phase.value!r} is not a phase this vibey knows; no transition "
                    "out of it is legal here",
                )
            )
        if request.to not in PhaseSupport._EDGES.get(state.phase, frozenset()):
            return Denied((f"{state.phase} -> {request.to} is not a legal edge",))

        if state.cycle > state.max_cycles and request.to is not Phase.ABANDONED:
            return Denied((f"cycle {state.cycle} exceeds max_cycles {state.max_cycles}",))

        guard = PhaseSupport._GUARDS.get((state.phase, request.to))
        if guard is not None:
            violations = guard(request.evidence)
            if violations:
                return Denied(violations)

        return PhaseSupport.ALLOWED

    @staticmethod
    def next_phase_after_design(
        *, visual_decision: VisualDecision, spec_is_buildable: bool
    ) -> Phase:
        """Choose the optional visual interstitial or the direct BUILD path."""
        if not spec_is_buildable:
            raise InvalidPhaseError("cannot route out of DESIGN with a non-buildable spec")
        if visual_decision is VisualDecision.OPTED_IN:
            return Phase.VISUAL_DESIGN
        return Phase.BUILD

    @staticmethod
    def next_phase_after_review(findings: Sequence[FindingRef], *, strict_loopback: bool) -> Phase:
        """The routing decision from ADR-0010, isolated so it is trivially testable."""
        if not findings:
            return Phase.DONE
        if strict_loopback:
            return Phase.DESIGN
        if any(f.ambiguity is Ambiguity.NEEDS_CLARIFICATION for f in findings):
            return Phase.DESIGN
        return Phase.BUILD

    @staticmethod
    def next_phase_after_deploy_review(
        findings: Sequence[FindingRef] = (),
        *,
        demo_accepted: bool = False,
        target_changed: bool = False,
        retry_unambiguous: bool = False,
        code_defect: bool = False,
    ) -> Phase:
        """The routing decision from ADR-0013 for Phase ⑥ DEPLOY REVIEW."""
        if demo_accepted or (
            not findings and not target_changed and not retry_unambiguous and not code_defect
        ):
            return Phase.DONE
        if code_defect:
            return Phase.DESIGN
        if target_changed:
            return Phase.DEPLOY_DESIGN
        if retry_unambiguous:
            return Phase.DEPLOY_EXECUTE
        return Phase.DONE
