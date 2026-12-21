# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The qwenloop context keeps its own literal default model (its domain may not import the engine's); this pins the two."""

import ast
from pathlib import Path

from vibey.domain.engine.services.sovereign_model import SovereignModel

RUNNER_CONFIG = (
    Path(__file__).resolve().parents[2] / "src/vibey/domain/qwenloop/services/config_support.py"
)


def test_the_runners_default_model_is_the_catalogues_default() -> None:
    tree = ast.parse(RUNNER_CONFIG.read_text(encoding="utf-8"))
    values = [
        node.value.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "DEFAULT_ENDPOINT_MODEL" for t in node.targets)
        and isinstance(node.value, ast.Constant)
    ]
    assert values == [SovereignModel.default_sovereign_tag()]
