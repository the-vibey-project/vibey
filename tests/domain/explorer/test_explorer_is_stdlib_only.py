# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The explorer imports the standard library and the family, and nothing else (#837, 10.a)."""

import ast
import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[3] / "src" / "vibey"


def test_every_explorer_module_imports_only_the_standard_library_and_vibey() -> None:
    modules = sorted(SOURCE.glob("*/explorer/**/*.py"))
    imported: set[str] = set()
    for module in modules:
        for node in ast.walk(ast.parse(module.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])

    assert modules
    assert imported - set(sys.stdlib_module_names) <= {"vibey"}
