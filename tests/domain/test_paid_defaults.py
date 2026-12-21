# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The one catalogue of sub-doctrine 8.b's four paid defaults."""

import pytest

from vibey.domain.engine.interfaces import PaidDefaultInterface, PaidDefaultsInterface
from vibey.domain.engine.paid_defaults import (
    DEFAULT_PAID_DEFAULTS,
    PAID_DECLARATION,
    PAID_DEFAULTS,
    PaidDefaults,
    PaidSurface,
)


@pytest.mark.parametrize(
    ("surface", "product", "adapter", "role"),
    [
        (
            PaidSurface.ENGINE,
            "Claude",
            "claudeloop",
            "paidloop's default model, through claudeloop",
        ),
        (PaidSurface.IDE, "VS Code", "vscode-paid", "the default IDE for paid loops"),
        (PaidSurface.CLOUD, "AWS", "aws", "the default paid cloud"),
        (PaidSurface.FORGE, "GitHub", "github", "the default paid forge"),
    ],
)
def test_the_four_paid_defaults_are_8b_s(
    surface: PaidSurface, product: str, adapter: str, role: str
) -> None:
    default = PAID_DEFAULTS.default_for(surface)
    assert (default.surface, default.product, default.adapter, default.role) == (
        surface,
        product,
        adapter,
        role,
    )


def test_an_unnamed_paid_declaration_resolves_to_the_fixed_default() -> None:
    assert PAID_DECLARATION == "paid"
    assert PAID_DEFAULTS.resolve(PaidSurface.CLOUD, "paid") == "aws"
    assert PAID_DEFAULTS.resolve(PaidSurface.FORGE, "paid") == "github"
    assert PAID_DEFAULTS.resolve(PaidSurface.ENGINE, "paid") == "claudeloop"
    assert PAID_DEFAULTS.resolve(PaidSurface.IDE, "paid") == "vscode-paid"


@pytest.mark.parametrize("value", ["azure", "openstack", "gitlab", "Paid", " paid", ""])
def test_a_named_value_is_never_rewritten(value: str) -> None:
    assert PAID_DEFAULTS.resolve(PaidSurface.CLOUD, value) == value


def test_the_sovereign_defaults_pass_through_untouched() -> None:
    assert PAID_DEFAULTS.resolve(PaidSurface.CLOUD, "openstack") == "openstack"
    assert PAID_DEFAULTS.resolve(PaidSurface.FORGE, "forgejo") == "forgejo"


def test_explain_names_the_declaration_and_the_rule() -> None:
    assert PAID_DEFAULTS.default_for(PaidSurface.CLOUD).explain("paid") == (
        "aws (declared 'paid': AWS is the default paid cloud, sub-doctrine 8.b)"
    )


def test_a_catalogue_must_name_every_surface_once() -> None:
    with pytest.raises(ValueError, match="missing forge"):
        PaidDefaults(DEFAULT_PAID_DEFAULTS[:3])
    with pytest.raises(ValueError, match="engine twice"):
        PaidDefaults(DEFAULT_PAID_DEFAULTS + DEFAULT_PAID_DEFAULTS[:1])
    with pytest.raises(ValueError) as raised:
        PaidDefaults(DEFAULT_PAID_DEFAULTS[:2])
    assert str(raised.value) == (
        "paid defaults must name every surface exactly once: missing cloud, forge"
    )


def test_the_declaration_word_is_configurable() -> None:
    catalogue = PaidDefaults(declaration="declared-paid")
    assert catalogue.declaration == "declared-paid"
    assert catalogue.resolve(PaidSurface.CLOUD, "declared-paid") == "aws"
    assert catalogue.is_declaration("paid") is False
    assert PAID_DEFAULTS.is_declaration("paid") is True


def test_surfaces_come_in_enum_order() -> None:
    assert PAID_DEFAULTS.surfaces == tuple(PaidSurface)
    assert [s.value for s in PaidSurface] == ["engine", "ide", "cloud", "forge"]


def test_the_catalogue_satisfies_its_interfaces() -> None:
    assert isinstance(PAID_DEFAULTS, PaidDefaultsInterface)
    assert isinstance(PAID_DEFAULTS.default_for(PaidSurface.CLOUD), PaidDefaultInterface)
