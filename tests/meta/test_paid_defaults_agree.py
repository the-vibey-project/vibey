# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""8.b's default paid forge is one fact held twice, so the two copies are bound here.

vibey's catalogue (`PaidDefaults`) names it, and vibey-gh keeps its own copy because the gh
context must not import vibey's catalogue. A second copy of a fact is allowed only with a
written reason and a check that binds it (10.e, 12.c). This is that check.
"""

from vibey.domain.engine.models.paid_surface import PaidSurface
from vibey.domain.engine.services.paid_defaults import PaidDefaults
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.platform_config import PlatformConfig

DISAGREE = (
    "vibey.domain.engine.services.paid_defaults and "
    "vibey.infrastructure.gh.services.infrastructure_gh_config disagree on 8.b's default paid "
    "forge; change both in one commit"
)


def test_both_name_the_same_default_paid_forge():
    forge = PaidDefaults.paid_defaults().default_for(PaidSurface.FORGE)
    assert forge.adapter == InfrastructureGhConfig.PAID_DEFAULT_PLATFORM_KIND, DISAGREE


def test_both_speak_the_same_declaration_word():
    word = InfrastructureGhConfig.PAID_PLATFORM_KIND
    assert word == PaidDefaults.PAID_DECLARATION, DISAGREE
    assert PaidDefaults.paid_defaults().declaration == word, DISAGREE


def test_vibey_gh_resolves_the_declaration_where_vibey_says_it_goes():
    declared = PaidDefaults.PAID_DECLARATION
    expected = PaidDefaults.paid_defaults().resolve(PaidSurface.FORGE, declared)
    assert PlatformConfig(kind=declared).kind == expected, DISAGREE
