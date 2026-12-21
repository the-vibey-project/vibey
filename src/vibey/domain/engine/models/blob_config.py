# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BlobConfig:
    """`[blob]`: the Blob storage surface (sovereign default: Garage, S3 API)."""

    url: str | None = None
    access_key: str | None = None
    secret_key: str | None = None
    region: str = "us-east-1"
