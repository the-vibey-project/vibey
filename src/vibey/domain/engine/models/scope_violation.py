# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).


class ScopeViolation(Exception):
    def __init__(self, path: str, reason: str) -> None:
        super().__init__(f"Scope violation on '{path}': {reason}")
        self.path = path
        self.reason = reason
