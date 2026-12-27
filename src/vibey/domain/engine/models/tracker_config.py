# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TrackerConfig:
    """`[tracker]`: the Issue Tracker surface (sovereign default: Plane).

    Plane's work-item routes are workspace-scoped
    (`/api/v1/workspaces/{workspace_slug}/projects/{project_id}/work-items/`),
    so both identifiers are required to address a project.
    """

    url: str | None = None
    token: str | None = None
    workspace_slug: str | None = None
    project_id: str | None = None
