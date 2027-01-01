# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import pytest

from vibey.domain.engine.models.build_config import BuildConfig
from vibey.domain.engine.models.build_slicing_config import (
    BuildSlicingConfig,
)
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.services.slicing import Slicing


def test_an_absent_table_is_the_default() -> None:
    config = BuildConfig.from_data({})
    assert config.slicing.max_children == Slicing.DEFAULT_MAX_CHILDREN
    assert isinstance(config, BuildConfig)
    assert isinstance(config.slicing, BuildSlicingConfig)


def test_max_children_is_read() -> None:
    assert (
        BuildConfig.from_data({"build": {"slicing": {"max_children": 5}}}).slicing.max_children == 5
    )


@pytest.mark.parametrize("bad", [1, 0, -3, True, "8", 2.5])
def test_a_cap_that_could_never_group_is_refused(bad: object) -> None:
    with pytest.raises(ConfigError, match="max_children"):
        BuildConfig.from_data({"build": {"slicing": {"max_children": bad}}})


def test_an_unknown_key_is_named() -> None:
    with pytest.raises(ConfigError, match=r"build.slicing.wide"):
        BuildConfig.from_data({"build": {"slicing": {"wide": 1}}})
    with pytest.raises(ConfigError, match=r"build.extra"):
        BuildConfig.from_data({"build": {"extra": {}}})


def test_the_table_reader_alone_applies_the_default() -> None:
    assert (
        BuildSlicingConfig.from_table({}, "build.slicing").max_children
        == Slicing.DEFAULT_MAX_CHILDREN
    )


def test_review_plan_is_off_unless_declared() -> None:
    assert not BuildConfig.from_data({}).review_plan
    assert BuildConfig.from_data({"build": {"review_plan": True}}).review_plan
    with pytest.raises(ConfigError, match="review_plan"):
        BuildConfig.from_data({"build": {"review_plan": "yes"}})


def test_shared_files_are_read_from_the_build_table() -> None:
    config = BuildConfig.from_data(
        {"build": {"shared_file_items": 5, "shared_files": ["app/routes.ts", "db/*"]}}
    )

    assert config.shared_file_items == 5
    assert config.shared_files == ("app/routes.ts", "db/*")
    assert BuildConfig.from_data({}).shared_file_items == BuildConfig.DEFAULT_SHARED_FILE_ITEMS


@pytest.mark.parametrize(
    ("table", "message"),
    [
        ({"shared_file_items": 0}, "at least 1"),
        ({"shared_file_items": True}, "at least 1"),
        ({"shared_files": "app/routes.ts"}, "list of strings"),
        ({"shared_files": [1]}, "list of strings"),
        ({"DEFAULT_SHARED_FILE_ITEMS": 9}, "not a \\[build\\] table"),
    ],
)
def test_a_bad_shared_file_setting_is_refused(table: dict[str, object], message: str) -> None:
    with pytest.raises(ConfigError, match=message):
        BuildConfig.from_data({"build": table})


def test_re_running_a_failed_gate_is_on_unless_declared_off() -> None:
    assert BuildConfig.from_data({}).rerun_failed_gates
    assert not BuildConfig.from_data({"build": {"rerun_failed_gates": False}}).rerun_failed_gates
    with pytest.raises(ConfigError, match="build.rerun_failed_gates"):
        BuildConfig.from_data({"build": {"rerun_failed_gates": "no"}})
