# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import pytest

from vibey.domain.engine.services.vm_template_reference import VmTemplateReference


@pytest.mark.parametrize(
    "value", ["ubuntu-lts", "template:debian", "template://alpine", "/srv/vibey/job.yaml", "a@b+c"]
)
def test_a_template_name_or_local_path_is_accepted(value: str) -> None:
    assert VmTemplateReference.check(value) == value


@pytest.mark.parametrize(
    "value",
    ["", "-x", "--plain", "https://h/x.yaml", "http://h/x", "a b", "a/../b", "x;y", "a" * 256],
)
def test_anything_else_is_refused(value: str) -> None:
    with pytest.raises(ValueError, match="not a Lima template reference"):
        VmTemplateReference.check(value)
