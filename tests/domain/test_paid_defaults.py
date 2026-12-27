# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The one catalogue of sub-doctrine 8.b's four paid defaults."""

import pytest

from vibey.domain.engine.models.paid_surface import PaidSurface
from vibey.domain.engine.services.interfaces.paid_default_interface import PaidDefaultInterface
from vibey.domain.engine.services.interfaces.paid_defaults_interface import PaidDefaultsInterface
from vibey.domain.engine.services.paid_defaults import PaidDefaults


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
        (
            PaidSurface.CLOUD,
            "Azure",
            "azure",
            "the default paid cloud until the AWS adapter exists",
        ),
        (PaidSurface.FORGE, "GitHub", "github", "the default paid forge"),
    ],
)
def test_the_four_paid_defaults_are_8b_s(
    surface: PaidSurface, product: str, adapter: str, role: str
) -> None:
    default = PaidDefaults.paid_defaults().default_for(surface)
    assert (default.surface, default.product, default.adapter, default.role) == (
        surface,
        product,
        adapter,
        role,
    )


def test_an_unnamed_paid_declaration_resolves_to_the_fixed_default() -> None:
    assert PaidDefaults.PAID_DECLARATION == "paid"
    assert PaidDefaults.paid_defaults().resolve(PaidSurface.CLOUD, "paid") == "azure"
    assert PaidDefaults.paid_defaults().resolve(PaidSurface.FORGE, "paid") == "github"
    assert PaidDefaults.paid_defaults().resolve(PaidSurface.ENGINE, "paid") == "claudeloop"
    assert PaidDefaults.paid_defaults().resolve(PaidSurface.IDE, "paid") == "vscode-paid"


@pytest.mark.parametrize("value", ["azure", "openstack", "gitlab", "Paid", " paid", ""])
def test_a_named_value_is_never_rewritten(value: str) -> None:
    assert PaidDefaults.paid_defaults().resolve(PaidSurface.CLOUD, value) == value


def test_the_sovereign_defaults_pass_through_untouched() -> None:
    assert PaidDefaults.paid_defaults().resolve(PaidSurface.CLOUD, "openstack") == "openstack"
    assert PaidDefaults.paid_defaults().resolve(PaidSurface.FORGE, "forgejo") == "forgejo"


def test_explain_names_the_declaration_and_the_rule() -> None:
    assert PaidDefaults.paid_defaults().default_for(PaidSurface.CLOUD).explain("paid") == (
        "azure (declared 'paid': Azure is the default paid cloud until the AWS adapter exists, "
        "sub-doctrine 8.b)"
    )


def test_a_catalogue_must_name_every_surface_once() -> None:
    with pytest.raises(ValueError, match="missing forge"):
        PaidDefaults(PaidDefaults.DEFAULT_PAID_DEFAULTS[:3])
    with pytest.raises(ValueError, match="engine twice"):
        PaidDefaults(PaidDefaults.DEFAULT_PAID_DEFAULTS + PaidDefaults.DEFAULT_PAID_DEFAULTS[:1])
    with pytest.raises(ValueError) as raised:
        PaidDefaults(PaidDefaults.DEFAULT_PAID_DEFAULTS[:2])
    assert str(raised.value) == (
        "paid defaults must name every surface exactly once: missing cloud, forge"
    )


def test_the_declaration_word_is_configurable() -> None:
    catalogue = PaidDefaults(declaration="declared-paid")
    assert catalogue.declaration == "declared-paid"
    assert catalogue.resolve(PaidSurface.CLOUD, "declared-paid") == "azure"
    assert catalogue.is_declaration("paid") is False
    assert PaidDefaults.paid_defaults().is_declaration("paid") is True


def test_surfaces_come_in_enum_order() -> None:
    assert PaidDefaults.paid_defaults().surfaces == tuple(PaidSurface)
    assert [s.value for s in PaidSurface] == ["engine", "ide", "cloud", "forge"]


def test_the_catalogue_satisfies_its_interfaces() -> None:
    assert isinstance(PaidDefaults.paid_defaults(), PaidDefaultsInterface)
    assert isinstance(
        PaidDefaults.paid_defaults().default_for(PaidSurface.CLOUD), PaidDefaultInterface
    )
