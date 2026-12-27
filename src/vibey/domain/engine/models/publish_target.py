# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PublishTarget:
    """What the project's checkout looks like to a publisher.

    `remote_url` is None when the checkout has no remote of the configured name: that is what
    makes a project new. `default_branch` is the remote's, when it could be read, and
    `remote_empty` says the remote has no branches at all: a repository an earlier attempt
    created and did not get to push to, which is finished by pushing, not by a pull request.
    """

    branch: str
    remote: str
    remote_url: str | None
    default_branch: str | None
    repo_path: str
    remote_empty: bool = False

    @property
    def has_remote(self) -> bool:
        return self.remote_url is not None
