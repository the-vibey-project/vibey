# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`paidloop` written where an engine id goes declares its default adapter alone (#751)."""

from __future__ import annotations

import pytest

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.services.config import Config
from vibey.domain.engine.services.engine import Engine


def _parsed(extra: str) -> object:
    return Config.load_config_from_string('[project]\nname = "x"\n' + extra)


def test_the_keyword_expands_to_the_paid_default_alone() -> None:
    assert Engine.expand_loop_keywords(("paidloop",)) == (Engine.paid_default_engine().value,)


def test_expanding_keeps_order_and_drops_duplicates() -> None:
    names = ("paidloop", "claudeloop", "codexloop")

    assert Engine.expand_loop_keywords(names) == ("claudeloop", "codexloop")


def test_sovereignloop_is_not_a_keyword() -> None:
    assert Engine.expand_loop_keywords(("sovereignloop", "nope")) == ("sovereignloop", "nope")


def test_enabled_paidloop_declares_claudeloop_alone() -> None:
    config = _parsed('[engines]\nenabled = ["paidloop"]\n')

    assert config.engines.enabled == ("claudeloop",)


def test_weights_and_phase_engines_accept_the_keyword() -> None:
    config = _parsed('[engines.weights]\npaidloop = 3\n[phases.build]\nengines = ["paidloop"]\n')

    assert config.engines.weights == {"claudeloop": 3}
    assert config.phases.build.engines == ("claudeloop",)


def test_a_weight_for_the_keyword_and_for_its_adapter_is_refused() -> None:
    with pytest.raises(ConfigError, match="paidloop is claudeloop"):
        _parsed("[engines.weights]\npaidloop = 3\nclaudeloop = 1\n")
