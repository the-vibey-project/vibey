# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import pytest

from vibey.domain.engine.models.declared_runner import DeclaredRunner


def test_reconcile_commands_are_read_from_gates() -> None:
    runner = DeclaredRunner.from_config({"gates": {"reconcile": [" alembic merge heads "]}})

    assert runner.reconcile == ("alembic merge heads",)
    assert DeclaredRunner.from_config({"gates": {}}).reconcile == ()


@pytest.mark.parametrize("value", ["make join", [1], [""], ["sh -c 'open"]])
def test_a_reconcile_value_that_cannot_run_is_refused(value: object) -> None:
    with pytest.raises(ValueError, match="gates.reconcile"):
        DeclaredRunner.from_config({"gates": {"reconcile": value}})


def test_generated_paths_are_read_with_the_command_that_regenerates_them() -> None:
    gates = {"generated": [" api/*.json "], "reconcile": ["make api"]}

    assert DeclaredRunner.from_config({"gates": gates}).generated == ("api/*.json",)


@pytest.mark.parametrize("value", ["api/*.json", [1], [""]])
def test_a_generated_value_that_is_not_paths_is_refused(value: object) -> None:
    with pytest.raises(ValueError, match="gates.generated"):
        DeclaredRunner.from_config({"gates": {"generated": value, "reconcile": ["make api"]}})


def test_generated_paths_need_something_to_regenerate_them() -> None:
    """Otherwise one side's copy is kept, stale, and nothing says so."""
    with pytest.raises(ValueError, match="gates.reconcile"):
        DeclaredRunner.from_config({"gates": {"generated": ["api.json"]}})
