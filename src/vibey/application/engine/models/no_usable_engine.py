# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).


class NoUsableEngine(Exception):
    """No engine can take the job, and waiting cannot change that: a person must."""

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail
