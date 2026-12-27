# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.publish_kind import PublishKind
from vibey.domain.engine.services.interfaces.publish_plan_interface import PublishPlanInterface


@dataclass(frozen=True, slots=True)
class PublishPlan(PublishPlanInterface):
    """Exactly what publishing will do. Shown to the person before it happens."""

    kind: PublishKind
    branch: str
    remote: str
    base: str
    title: str
    body: str
    draft: bool
    repo_name: str
    owner: str | None
    visibility: str
    description: str
    existing_remote: str | None = None
    """The empty remote an earlier attempt created: nothing is created, the branch is pushed."""

    def summary(self) -> str:
        """The plan as the interview prompt prints it."""
        if self.kind is PublishKind.PULL_REQUEST:
            state = "a draft pull request" if self.draft else "a pull request ready for review"
            return (
                f"Push branch {self.branch} to {self.remote} and open {state} into "
                f"{self.base}.\nTitle: {self.title}"
            )
        if self.existing_remote is not None:
            return (
                f"Push branch {self.branch} to the empty repository at {self.existing_remote} "
                f"as {self.base}."
            )
        owner = f"{self.owner}/" if self.owner else ""
        return (
            f"Create the {self.visibility} GitHub repository {owner}{self.repo_name} and push "
            f"branch {self.branch} to it as {self.base}.\nDescription: {self.description}"
        )
