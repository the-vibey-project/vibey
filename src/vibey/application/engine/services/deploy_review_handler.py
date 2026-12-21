# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping

from vibey.application.engine.services.interfaces.deploy_review_handler_interface import (
    DeployReviewHandlerInterface,
)


class DeployReviewHandler(DeployReviewHandlerInterface):
    """Phase ⑥ DEPLOY REVIEW demo and failure triage handlers (Milestone 10 task 10.10)."""

    @staticmethod
    def _gate_action(answer: Mapping[str, object]) -> str:
        """A demo gate answers {"verdict": ...}; a triage gate {"choice": ...}.
        DeployReviewRoutingHandler already accepts every option spelling either
        gate offers (lowered), so the extracted value passes through verbatim."""
        for key in ("verdict", "choice"):
            value = answer.get(key)
            if value is not None:
                return str(value)
        return str(next(iter(answer.values()), "approve"))
