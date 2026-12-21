# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Can the sovereign lane serve right now? Read, never assumed (ADR-0060).

The heartbeat tells the PR-review gate it may schedule the sovereign review. That is a claim
about two things this machine can check before it makes it:

- **the runner** -- a self-hosted runner carrying `[pr_automation.fallback] runner_label` is
  registered with the repository `[runners]` declares, and GitHub reports it `online`. Read
  from GitHub's runners API with the runner's OWN credential (`[runners] gh_config_dir`, every
  ambient token stripped), the one login on this machine that holds the Administration
  permission the API needs. A busy runner counts: it takes the next job when it finishes, and
  withholding its heartbeat would stale the lane out during every long review.
- **the model** -- the endpoint `[pr_automation.fallback] base_url` names answers, and holds
  `[pr_automation.fallback] model`. Read through `vibey.infrastructure.gh.services.ollama_model_sampler.OllamaModelSampler`, the same
  reader the fit calculus uses, so there is one way in the tree to ask a runner what it holds.

Both are always checked and every failure is named, so a refusal says everything that is
wrong at once. A check that could not be read is a failure: the lane is serving only when
every answer came back positive.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LaneState:
    """Whether the lane can serve, and why. Satisfies `LaneStateInterface` by shape: a frozen
    dataclass cannot inherit the protocol's read-only properties."""

    serving: bool
    reason: str
