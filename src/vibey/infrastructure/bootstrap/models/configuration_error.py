# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.infrastructure.bootstrap.models.repository_error import RepositoryError


class ConfigurationError(RepositoryError):
    """
    Exception raised when configuration loading or access fails.

    This exception is raised when:
    - Azure App Configuration connection fails
    - Configuration values are missing or invalid
    - Configuration refresh operations fail
    - Configuration loading encounters critical errors
    """

    pass
