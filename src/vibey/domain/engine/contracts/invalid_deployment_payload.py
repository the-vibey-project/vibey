# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.vibey_error import VibeyError


class InvalidDeploymentPayload(VibeyError):
    """A deployment spec payload that is not one: a missing key or a value of the wrong type.
    The message names the path at fault. An exception type, so it has no interface beside it."""
