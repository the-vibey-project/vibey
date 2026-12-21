# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Extra coverage for API params helpers."""

from __future__ import annotations

import inspect

from openai import NotGiven, Omit

from vibey.infrastructure.codexloop.controllers.scalar_param import ScalarParam

_OMIT = Omit()
_NOT_GIVEN = NotGiven()


def test_union_and_optional_normalization() -> None:
    assert ScalarParam.is_scalar_annotation(int | None)
    assert ScalarParam.is_scalar_annotation(str | Omit)
    assert ScalarParam.typer_type_for_annotation("bool") is bool
    assert ScalarParam.typer_type_for_annotation("float") is float


def test_build_call_kwargs_merges_scalars_and_skips_none() -> None:
    def sample(
        self,
        model: str,
        n: int | Omit = _OMIT,
        extra_headers: object | None = None,
    ) -> None:
        del self, model, n, extra_headers

    kwargs = ScalarParam.build_call_kwargs(
        inspect.signature(sample),
        json_payload={"model": "gpt"},
        scalar_values={"n": None},
    )
    assert kwargs == {"model": "gpt"}


def test_not_given_default_is_omit_like() -> None:
    def sample(self, timeout: float | NotGiven = _NOT_GIVEN) -> None:
        del self, timeout

    kwargs = ScalarParam.build_call_kwargs(
        inspect.signature(sample),
        json_payload={},
        scalar_values={"timeout": 1.5},
    )
    assert kwargs["timeout"] == 1.5


def test_normalize_string_forms_and_defaults() -> None:
    from vibey.infrastructure.codexloop.controllers.scalar_param import ScalarParam

    assert ScalarParam._normalize_annotation("Optional[int]") is int
    assert ScalarParam._normalize_annotation("None | str") is str
    assert ScalarParam._normalize_annotation("Omit | float") is float
    assert ScalarParam._normalize_annotation("int | Omit") is int
    assert ScalarParam._normalize_annotation("list[str] | None") == "list[str] | None"
    assert ScalarParam._normalize_annotation(int | str) == (int | str)
    assert ScalarParam.is_scalar_annotation(inspect.Parameter.empty) is False
    assert ScalarParam.is_scalar_annotation("mystery") is False
    assert ScalarParam.is_scalar_annotation("int") is True
    assert ScalarParam.is_scalar_annotation(list[str]) is False
    assert ScalarParam.is_scalar_annotation(object) is False
    assert ScalarParam.typer_type_for_annotation("int") is int

    def sample(self, n: int = 3, extra_headers: object | None = None) -> None:
        del self, n, extra_headers

    kwargs = ScalarParam.build_call_kwargs(
        inspect.signature(sample),
        json_payload={},
        scalar_values={},
    )
    assert kwargs["n"] == 3
