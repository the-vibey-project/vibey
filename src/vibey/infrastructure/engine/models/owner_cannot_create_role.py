# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.vibey_error import VibeyError


class OwnerCannotCreateRole(VibeyError):
    """The owner may not create the missing application role."""

    def __init__(self, app_role: str) -> None:
        self.app_role = app_role
        super().__init__(
            f"the application role {app_role!r} does not exist and the owner lacks "
            "CREATEROLE: create it as a role that may (CREATE ROLE "
            f"{app_role} LOGIN PASSWORD '...'), then run `vibey migrate` again"
        )
