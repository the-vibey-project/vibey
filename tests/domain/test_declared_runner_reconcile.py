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
