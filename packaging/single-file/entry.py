# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""PyInstaller's entry script for the single-file vibey (ADR-0019 step 2).

Module-level code by necessity: PyInstaller runs this file as `__main__`. The dispatch itself
is `MultiCallDispatcher`, a class with an interface beside it (9.b).
"""

import sys

from vibey.cli.engine.services.multi_call_dispatcher import MultiCallDispatcher

raise SystemExit(MultiCallDispatcher().main(sys.argv))
