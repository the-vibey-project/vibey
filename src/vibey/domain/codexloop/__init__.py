# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Pure domain layer — stdlib only."""

from vibey.domain.codexloop.error_codes import ErrorClass, classify_code
from vibey.domain.codexloop.errors import (
    AuthError,
    BudgetExceeded,
    CapacityError,
    CodexBinaryError,
    CodexloopError,
    CodexProtocolError,
    ConfigurationError,
    WaitDeadlineExceeded,
)

__all__ = [
    "AuthError",
    "BudgetExceeded",
    "CapacityError",
    "CodexBinaryError",
    "CodexloopError",
    "CodexProtocolError",
    "ConfigurationError",
    "ErrorClass",
    "WaitDeadlineExceeded",
    "classify_code",
]
