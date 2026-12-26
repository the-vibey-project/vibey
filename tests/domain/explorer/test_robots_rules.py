# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""robots.txt read as RFC 9309 says: one group, longest match, `*` and `$` (#840)."""

import pytest

from vibey.domain.explorer.services.interfaces.robots_rules_interface import RobotsRulesInterface
from vibey.domain.explorer.services.robots_rules import RobotsRules

AGENT = "vibey-explorer/1.0 (+https://example.org/bot)"


@pytest.mark.parametrize(
    ("text", "path", "allowed"),
    [
        ("", "/x", True),
        ("User-agent: *\nDisallow: /", "/x", False),
        ("User-agent: *\nDisallow: /", "/robots.txt", True),
        ("User-agent: *\nDisallow:", "/x", True),
        # the longest match wins, whichever comes first; a tie allows
        ("User-agent: *\nAllow: /\nDisallow: /private", "/private/x", False),
        ("User-agent: *\nDisallow: /a\nAllow: /a/b", "/a/b", True),
        ("User-agent: *\nDisallow: /a\nAllow: /a", "/a", True),
        # wildcards and the end anchor
        ("User-agent: *\nDisallow: /*.pdf", "/docs/a.pdf?x=1", False),
        ("User-agent: *\nDisallow: /*.pdf$", "/docs/a.pdf?x=1", True),
        ("User-agent: *\nDisallow: /*.pdf$", "/docs/a.pdf", False),
        ("User-agent: *\nDisallow: /exact$", "/exact", False),
        ("User-agent: *\nDisallow: /exact$", "/exactly", True),
        ("User-agent: *\nDisallow: /a*b*c", "/a-b-c", False),
        ("User-agent: *\nDisallow: /a*b*c", "/a-c-b", True),
        ("User-agent: *\nDisallow: /a*b*c$", "/abcx", True),
        ("User-agent: *\nDisallow: /ab*b$", "/ab", True),
        ("User-agent: *\nDisallow: /a*zz*c", "/a-c", True),
        ("User-agent: *\nDisallow: *x", "/y/x", False),
        # its own group replaces `*`; groups for one agent merge; agents may share a group
        ("User-agent: *\nDisallow: /\nUser-agent: Vibey-Explorer\nDisallow: /a", "/b", True),
        ("User-agent: vibey-explorer\nDisallow:\nUser-agent: *\nDisallow: /", "/b", True),
        (
            "User-agent: vibey-explorer\nDisallow: /a\nUser-agent: vibey-explorer\nDisallow: /b",
            "/b",
            False,
        ),
        ("User-agent: other\nUser-agent: vibey-explorer\nDisallow: /a", "/a", False),
        ("User-agent: other\nDisallow: /", "/a", True),
        # comments, other keys and lines that are not rules are skipped
        ("# hi\nUser-agent: * # all\nnonsense\nSitemap: /s\nDisallow: /a # no", "/a", False),
        ("Disallow: /", "/a", True),
        # percent-encoding compares by meaning
        ("User-agent: *\nDisallow: /%7euser", "/~user", False),
        ("User-agent: *\nDisallow: /café", "/caf%c3%a9", False),
        ("User-agent: *\nDisallow: /a%2Fb", "/a/b", True),
    ],
)
def test_a_path_is_judged_as_the_standard_says(text: str, path: str, allowed: bool) -> None:
    assert RobotsRules.from_text(text, AGENT).allowed(path) is allowed


def test_an_agent_with_no_product_token_reads_the_star_group() -> None:
    assert not RobotsRules.from_text("User-agent: *\nDisallow: /", "9000").allowed("/a")


def test_disallow_all_refuses_every_path() -> None:
    rules = RobotsRules.disallow_all()

    assert isinstance(rules, RobotsRulesInterface)
    assert not rules.allowed("/")
