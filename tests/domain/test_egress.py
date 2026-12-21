# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import pytest

from vibey.domain.engine.models.egress_rule_error import EgressRuleError
from vibey.domain.engine.services.egress_policy import EgressPolicy
from vibey.domain.engine.services.interfaces.egress_policy_interface import EgressPolicyInterface


def test_an_empty_list_is_a_policy_that_allows_nothing() -> None:
    assert EgressPolicy.parse([]).hosts == ()
    assert EgressPolicy().allow_list == ""


def test_entries_are_kept_in_order_lower_cased_and_joined_for_the_gate() -> None:
    policy = EgressPolicy.parse(["API.Anthropic.com", " *.googleapis.com "])
    assert policy.hosts == ("api.anthropic.com", "*.googleapis.com")
    assert policy.allow_list == "api.anthropic.com,*.googleapis.com"


@pytest.mark.parametrize(
    "entry",
    [
        "",
        "   ",
        "*",
        "*.com",
        "https://github.com",
        "github.com/path",
        "user@github.com",
        "github.com?x",
        "git hub.com",
        "a.com,b.com",
        "github.com:443",
        "github.com:22",
        "10.0.0.1",
        "169.254.169.254",
        "::1",
        "*.10.0.0.1",
        "a*.github.com",
        "-bad.example.com",
        "bad..example.com",
        ("x" * 64) + ".com",
        ".".join(["abc"] * 90),
    ],
)
def test_an_entry_that_could_widen_the_list_is_refused(entry: str) -> None:
    with pytest.raises(EgressRuleError):
        EgressPolicy.parse([entry])


def test_a_non_string_entry_is_refused() -> None:
    with pytest.raises(EgressRuleError, match="is a string"):
        EgressPolicy.parse([443])


def test_one_bad_entry_refuses_the_whole_list() -> None:
    with pytest.raises(EgressRuleError):
        EgressPolicy.parse(["github.com", "*"])


def test_the_policy_satisfies_its_interface() -> None:
    assert isinstance(EgressPolicy(), EgressPolicyInterface)
