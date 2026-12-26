# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The entry `python -m vibey`. It needs a module-level call; the test harness's supervisor is spawned this way so that no console script is added (ADR-0037, ADR-0045 §13)."""

from vibey.cli.engine.controllers.main import Main

if __name__ == "__main__":
    Main.run()
