# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.services.publish_plan import PublishPlan


@dataclass(frozen=True, slots=True)
class PublishDecision:
    """What a person's answer settled: publish this plan, or do not."""

    plan: PublishPlan | None
    reason: str = ""

    @property
    def skipped(self) -> bool:
        return self.plan is None
