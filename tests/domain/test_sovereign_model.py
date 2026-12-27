# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import pytest

from vibey.domain.engine.services.interfaces.sovereign_models_interface import (
    SovereignModelsInterface,
)
from vibey.domain.engine.services.sovereign_model import SovereignModel
from vibey.domain.engine.services.sovereign_models import SovereignModels

HERETIC = "hf.co/mradermacher/gpt-oss-20b-heretic-v2-GGUF:MXFP4_MOE"


def test_the_default_is_the_heretic_build() -> None:
    assert SovereignModel.sovereign_catalog().default().key == "heretic"
    assert SovereignModel.default_sovereign_tag() == HERETIC
    assert (
        SovereignModel.sovereign_catalog().all()[0] is SovereignModel.sovereign_catalog().default()
    )


def test_the_catalogue_satisfies_its_interface() -> None:
    assert isinstance(SovereignModel.sovereign_catalog(), SovereignModelsInterface)


def test_both_builds_share_one_architecture_so_a_fit_carries_over() -> None:
    assert {m.family for m in SovereignModel.sovereign_models()} == {
        SovereignModel.SOVEREIGN_FAMILY
    }


def test_the_stock_build_is_the_library_tag() -> None:
    stock = SovereignModel.sovereign_catalog().by_key("stock")
    assert stock is not None and stock.tag == "gpt-oss:20b"


def test_a_key_is_found_whatever_its_case_and_padding() -> None:
    found = SovereignModel.sovereign_catalog().by_key("  HERETIC ")
    assert found is not None and found.tag == HERETIC
    assert SovereignModel.sovereign_catalog().by_key("llama") is None


def test_a_tag_names_its_build_exactly() -> None:
    assert SovereignModel.sovereign_catalog().variant_of(
        HERETIC
    ) is SovereignModel.sovereign_catalog().by_key("heretic")
    assert SovereignModel.sovereign_catalog().variant_of(
        " gpt-oss:20b "
    ) is SovereignModel.sovereign_catalog().by_key("stock")
    assert SovereignModel.sovereign_catalog().variant_of("gpt-oss:120b") is None
    assert SovereignModel.sovereign_catalog().same_family("gpt-oss:20b") is True
    assert SovereignModel.sovereign_catalog().same_family("qwen3:14b") is False


def test_a_key_resolves_to_its_tag_and_a_tag_is_left_alone() -> None:
    assert SovereignModel.sovereign_catalog().resolve("stock") == "gpt-oss:20b"
    assert SovereignModel.sovereign_catalog().resolve("qwen3:14b") == "qwen3:14b"


@pytest.mark.parametrize(
    ("environ", "explicit", "expected"),
    [
        ({}, None, HERETIC),
        ({}, "", HERETIC),
        ({"VIBEY_OLLAMA_MODEL": "   "}, None, HERETIC),
        ({SovereignModel.SOVEREIGN_MODEL_ENV: "stock"}, None, "gpt-oss:20b"),
        ({SovereignModel.SOVEREIGN_MODEL_ENV: "heretic"}, None, HERETIC),
        (
            {"VIBEY_OLLAMA_MODEL": "qwen3:14b", SovereignModel.SOVEREIGN_MODEL_ENV: "stock"},
            None,
            "qwen3:14b",
        ),
        ({"VIBEY_OLLAMA_MODEL": "qwen3:14b"}, "stock", "gpt-oss:20b"),
        ({"VIBEY_OLLAMA_MODEL": "stock"}, None, "gpt-oss:20b"),
    ],
)
def test_the_tag_follows_the_documented_precedence(
    environ: dict[str, str], explicit: str | None, expected: str
) -> None:
    assert (
        SovereignModel.sovereign_catalog().from_environment(environ, explicit=explicit) == expected
    )


def test_a_default_key_that_names_nothing_is_an_error_not_a_guess() -> None:
    with pytest.raises(LookupError, match="no sovereign model is keyed 'missing'"):
        SovereignModels(default_key="missing").default()


def test_a_catalogue_uses_the_models_it_is_given() -> None:
    only = SovereignModel.sovereign_models()[:1]
    catalogue = SovereignModels(models=only, default_key=only[0].key)
    assert catalogue.all() == only
    assert catalogue.default() is only[0]
