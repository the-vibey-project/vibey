# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class WorkflowNamesConfig:
    """Every workflow name the rendered templates depend on.

    Templates chain by `workflow_run`, which matches a workflow's display NAME.
    Those names were hardcoded, which silently assumed every adopter calls its
    pipeline "CI" and its publish step "Release". vibey-bootstrap names its
    pipeline "CI/CD Pipeline", so the trigger never matched, its channel site
    never deployed, and its Pages URL served a fossil from an older publisher —
    with no error anywhere, because a `workflow_run` trigger that never matches
    simply never runs. The silence is the whole danger.

    Two kinds live here. `ci` and `release` name workflows the ADOPTER owns and
    vibey-gh never renders, so they genuinely differ per repository. The rest
    name vibey-gh's own templates; they are configurable so an adopter may
    rename them, and each template renders its own `name:` from the same field
    the other templates trigger on — so a rename moves both sides at once and
    the chain cannot drift.
    """

    # The adopter's own workflows — vibey-gh renders neither.
    ci: str = "CI"
    release: str = "Release"
    # vibey-gh's own templates.
    provenance: str = "Provenance"
    pr_evaluate: str = "PR evaluate"
    pr_review: str = "PR review"
    merge_train: str = "Merge train"
    promote: str = "Promote"
    release_surfaces: str = "Release surfaces"
    release_repair: str = "Release repair"
    github_release: str = "GitHub Release"
    repository_profile: str = "Repository profile"
    skip_markers: str = "Skip markers"
    changelog: str = "Changelog"
    branch_health: str = "Branch health"
    ruleset_drift: str = "Ruleset drift"
