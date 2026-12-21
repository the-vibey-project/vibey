# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from collections.abc import Mapping
from typing import TYPE_CHECKING

from vibey.infrastructure.gh.services.interfaces.feasibility_interface import FeasibilityInterface

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.stage import Stage


class Feasibility(FeasibilityInterface):
    """Feasibility over the six-materials state vector (#134; docs/paper.md, "six materials,
    three properties").

    The paper postulates that every dilemma in software delivery decomposes into six raw
    materials -- network, hardware, software, agent, information, agency -- each carrying
    three properties -- availability, stability, reliability. That is a state `x` of eighteen
    coordinates, and an operation `o` with requirement vector `r_o` is feasible exactly when
    `x ⪰ r_o`. This module is that sentence as code, with three things the paper leaves
    implicit made explicit:

    **Unknown is a value.** A coordinate nobody measured is not zero and not one; it is
    `None`, carrying where it would have come from. Feasibility is therefore three-valued:
    `no` as soon as one MEASURED coordinate falls short, `yes` only when every required one
    is measured and meets its minimum, and `unknown` in between. An unmeasured coordinate can
    lower confidence; it can never manufacture a `yes` (doctrine 10).

    **The path, not the step.** A run that dies at stage seven wasted stages one through six,
    so an operation is judged against every stage it must pass. The nine stages below are the
    default path, and each declares its requirement vector as data an adopter can replace.

    **Agency first.** A run that cannot merge is infeasible however healthy the hardware, and
    that was the common killer when this was written. Shortfalls are therefore reported with
    agency ahead of everything else, and which materials lead is configurable.

    Defaulted decisions, recorded where they bind (#134 was opened while the operator was
    away; each is overridable and listed in the pull request):

    - coordinates are on a 0..1 scale where **1 is peak** -- `x* = 1`, so the dilemma
      coordinate is `d = 1 - x`;
    - **φ is unspecified**: the dilation each shortfall imposes on duration is not measured
      yet, so nothing here computes `T(o)` or the repair gradient `-∇_d T`; the report says
      so rather than presenting a heuristic ordering as a gradient;
    - **paid credit is agency** -- permission to act by spending -- not hardware or software;
    - stability and reliability are **not gated** by the default stages: a shortfall there
      dilates duration through φ rather than making work impossible, and φ is unspecified.

    Nothing here performs I/O. Coordinates arrive already measured; this module only judges
    them.
    """

    MATERIALS = ("network", "hardware", "software", "agent", "information", "agency")

    PROPERTIES = ("availability", "stability", "reliability")

    PEAK = 1.0

    YES = "yes"

    NO = "no"

    UNKNOWN = "unknown"

    DEFAULT_MINIMUM = 1.0

    DEFAULT_REPORT_FIRST = ("agency",)

    MEASURED_BY: Mapping[tuple[str, str], str] = {
        ("network", "availability"): "reachability of every endpoint the stage needs",
        ("network", "stability"): "variance of reachability and latency over time",
        (
            "network",
            "reliability",
        ): "whether the network delivers what it claims (loss, corruption)",
        ("hardware", "availability"): (
            "the fit calculus: whether this machine's memory and paging can host the local model"
        ),
        ("hardware", "stability"): "drift in free memory, paging pressure and thermals over time",
        ("hardware", "reliability"): "whether the machine computes correctly (faults, wear)",
        ("software", "availability"): (
            "the fit calculus: whether the local runner holds the model; tool versions against pins"
        ),
        ("software", "stability"): "version and configuration drift",
        ("software", "reliability"): "whether the software behaves as specified",
        ("agent", "availability"): "a model or a human present to act, and their load",
        ("agent", "stability"): "turnover, fatigue and load over time",
        ("agent", "reliability"): "historical success rate when acting",
        (
            "information",
            "availability",
        ): "required inputs at hand: specification, docs, credentials",
        ("information", "stability"): "staleness and drift of those inputs",
        ("information", "reliability"): "whether the inputs are true when consulted",
        ("agency", "availability"): (
            "permissions actually held: merge rights, token scopes, ruleset bypass, and paid"
            " credit — permission to act by spending is agency"
        ),
        ("agency", "stability"): "revocation risk of those permissions",
        ("agency", "reliability"): "whether each permission honours its grant when exercised",
    }

    @classmethod
    @functools.cache
    def default_stages(cls) -> tuple[Stage, ...]:
        from vibey.infrastructure.gh.services.stage import Stage

        return (
            Stage.needing(
                "install",
                "fetch the toolchain onto a machine that can host it, with permission to write it",
                "network",
                "hardware",
                "software",
                "agency",
            ),
            Stage.needing(
                "interview",
                "the operator and the design model, the ask, and the runner that serves the model",
                "agent",
                "information",
                "software",
            ),
            Stage.needing(
                "feature-branch",
                "build against the accepted specification and push a branch",
                "agent",
                "information",
                "hardware",
                "software",
                "agency",
            ),
            Stage.needing(
                "develop",
                "reviewed work merged into the integration branch",
                "agent",
                "network",
                "hardware",
                "software",
                "agency",
            ),
            Stage.needing(
                "develop-deployment",
                "deploy the integration branch with credentials that permit it",
                "network",
                "software",
                "agency",
            ),
            Stage.needing(
                "develop-validation",
                "check the deployment against its acceptance criteria",
                "agent",
                "information",
                "network",
            ),
            Stage.needing(
                "main",
                "promote the integration branch to the release branch: merge rights",
                "network",
                "agency",
            ),
            Stage.needing(
                "main-deployment",
                "deploy the release branch with credentials that permit it",
                "network",
                "software",
                "agency",
            ),
            Stage.needing(
                "main-validation",
                "check the release against its acceptance criteria",
                "agent",
                "information",
                "network",
            ),
        )

    @classmethod
    @functools.cache
    def stage_names(cls) -> tuple[str, ...]:
        return tuple(stage.name for stage in Feasibility.default_stages())
