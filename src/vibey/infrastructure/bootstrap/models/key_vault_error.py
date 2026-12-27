# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.infrastructure.bootstrap.models.repository_error import RepositoryError


class KeyVaultError(RepositoryError):
    """
    Exception raised when Key Vault operations fail.

    This exception is raised when:
    - Key Vault connection or authentication fails
    - Secret retrieval operations fail
    - Key Vault access is denied or unavailable
    """

    pass
