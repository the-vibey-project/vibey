# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which loop services an install needs (vibey#1029)."""

from pathlib import Path

from vibey.bootstrap.engine.services.interfaces.served_loops_interface import ServedLoopsInterface
from vibey.bootstrap.engine.services.served_loops import ServedLoops
from vibey.domain.engine.models.loop import Loop

SERVICE = '[project]\nname = "p"\n[engines]\ninvocation = "service"\n'


def test_the_default_install_needs_no_loop_service(tmp_path: Path) -> None:
    served = ServedLoops()

    assert isinstance(served, ServedLoopsInterface)
    assert served.names(tmp_path / "vibey.toml", {}) == ()


def test_service_mode_needs_the_loop_of_each_enabled_engine(tmp_path: Path) -> None:
    path = tmp_path / "vibey.toml"
    path.write_text(SERVICE)

    assert ServedLoops().names(path, {}) == (Loop.PAIDLOOP.value,)
    assert ServedLoops().names(path, {"VIBEY_FEATURE_GPTOSSLOOP": "1"}) == (
        "sovereignloop",
        "paidloop",
    )


def test_a_units_plan_reads_its_environment_file_only(tmp_path: Path) -> None:
    env = tmp_path / "vibey.env"
    env.write_text("VIBEY_ENGINE_INVOCATION=service\n")

    plan = ServedLoops().declared_plan(tmp_path / "vibey.toml", env)
    missing = ServedLoops().declared_plan(tmp_path / "vibey.toml", tmp_path / "none.env")

    assert [check.loop_id for check in plan.loops] == [Loop.PAIDLOOP]
    assert missing.loops == ()
