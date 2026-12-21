# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from pydantic import BaseModel, Field


class WorkflowRunBody(BaseModel):
    """A vibey command line to run on the repository's GitHub-hosted runners (ADR-0085)."""

    argv: list[str] = Field(
        min_length=1,
        max_length=200,
        description='The command line, without `vibey` or -w: for example ["status", "--json"].',
    )
