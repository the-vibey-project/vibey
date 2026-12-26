# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.vibey_error import VibeyError


class AwsCredentialsUnavailable(VibeyError):
    """A secret the AWS credentials need is not in the store. Names the key, never a value."""

    def __init__(self, key: str) -> None:
        self.key = key
        super().__init__(f"AWS credentials unavailable: secret {key!r} is not in the secrets store")
