# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The `VibeyProject` CRD accepts exactly the engine ids vibey has.

The chart's `spec.engines` enum is a deployment-facing copy of the engine vocabulary.
A hand-kept list beside an enum in code drifts; this is the check that it has not.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import yaml

from vibey.domain.engine.models.engine_id import EngineId

REPO = Path(__file__).resolve().parents[2]
CRD = REPO / "deploy" / "helm" / "vibey" / "templates" / "crd-vibeyproject.yaml"
ENGINES_ENUM = re.compile(r"^\s*engines:\n(?:\s+.*\n)*?\s+enum:\s*\[([^\]]*)\]", re.MULTILINE)


def test_the_crd_engine_enum_is_every_engine_id() -> None:
    match = ENGINES_ENUM.search(CRD.read_text(encoding="utf-8"))
    assert match is not None, f"no spec.engines enum found in {CRD.name}"
    declared = [name.strip() for name in match.group(1).split(",") if name.strip()]
    assert sorted(declared) == sorted(engine.value for engine in EngineId)


def test_the_crd_declares_the_child_environment_objects_the_handler_copies() -> None:
    """`spec.gates`, `spec.engineEnvironment` and `spec.loopProfile` are copied into the project record by
    `infrastructure/operator/handlers.py`; a field the CRD does not declare is pruned by
    the API server before the operator ever sees it."""
    text = CRD.read_text(encoding="utf-8")
    for field in (
        "gates:",
        "engineEnvironment:",
        "env_allow:",
        "isolate_python_env:",
        "loopProfile:",
    ):
        assert re.search(rf"^\s+{field}\n", text, re.MULTILINE), field


PYTHON_TYPES: dict[str, tuple[type, ...]] = {
    "string": (str,),
    "integer": (int,),
    "number": (int, float),
    "boolean": (bool,),
}


def _schema_nodes(node: Any) -> Iterator[dict[str, Any]]:
    if isinstance(node, dict):
        yield node
        node = list(node.values())
    if isinstance(node, list):
        for child in node:
            yield from _schema_nodes(child)


def test_the_crd_schema_is_one_the_api_server_accepts() -> None:
    """Kubernetes reads OpenAPI 3.0: an exclusive bound is a boolean beside the bound,
    and every `enum` value and `default` has the declared type. YAML 1.1 reads a bare
    `off` as `false`, so a string that looks like one has to be quoted."""
    lines = CRD.read_text(encoding="utf-8").splitlines()
    manifest = yaml.safe_load("\n".join(line for line in lines if "{{" not in line))
    for node in _schema_nodes(manifest["spec"]["versions"]):
        for bound in ("exclusiveMinimum", "exclusiveMaximum"):
            assert isinstance(node.get(bound, False), bool), (bound, node)
        kind = node.get("type")
        if isinstance(kind, str) and kind in PYTHON_TYPES:
            values = list(node.get("enum", []))
            values += [node["default"]] if "default" in node else []
            for value in values:
                assert isinstance(value, PYTHON_TYPES[kind]), (value, node)
