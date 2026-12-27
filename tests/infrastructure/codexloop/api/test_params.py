# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Unit tests for scalar parameter classification."""

from __future__ import annotations

import inspect

from vibey.infrastructure.codexloop.controllers.endpoint_spec import EndpointSpec
from vibey.infrastructure.codexloop.controllers.scalar_param import ScalarParam


def test_stringified_omit_union_is_scalar() -> None:
    assert ScalarParam.is_scalar_annotation("int | Omit")
    assert ScalarParam.is_scalar_annotation("str | None")


def test_files_retrieve_exposes_file_id_scalar() -> None:
    method = next(m for m in EndpointSpec.discover_surface() if m.path == "files.retrieve")
    fn = EndpointSpec.resolve_callable(method)
    scalars = {p.name for p in ScalarParam.scalar_parameters(inspect.signature(fn))}
    assert "file_id" in scalars
