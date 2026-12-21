# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.vibey_error import VibeyError


class AppRoleMissing(VibeyError):
    """The application role does not exist and nothing supplied a password to create it."""

    def __init__(self, app_role: str) -> None:
        self.app_role = app_role
        super().__init__(
            f"the application role {app_role!r} does not exist; create it as the owner "
            f"(CREATE ROLE {app_role} LOGIN PASSWORD '...') or give VIBEY_PG_URL a "
            "password so `vibey migrate` can create it"
        )
