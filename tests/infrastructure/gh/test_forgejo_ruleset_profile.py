# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`[rulesets.forgejo]`: per rule Forgejo cannot express, map it or waive it (#537, ADR-0096)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from vibey.infrastructure.gh.models.forgejo_rules_profile import ForgejoRulesProfile
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

ROOT = Path(__file__).resolve().parents[3]
REASON = "a reason long enough"


def load(tmp_path: Path, toml: str) -> ForgejoRulesProfile:
    (tmp_path / ".vibey-gh.toml").write_text(toml, encoding="utf-8")
    return InfrastructureGhConfig.load_config(tmp_path).rulesets.forgejo


@pytest.mark.parametrize("toml", ["", "[rulesets]\nenabled = true\n", "[rulesets.forgejo]\n"])
def test_forgejo_profile_defaults_refuse_everything(toml, tmp_path):
    profile = load(tmp_path, toml)
    assert profile == ForgejoRulesProfile()
    assert (profile.map, profile.waive) == ((), ())


@pytest.mark.parametrize(
    ("table", "message"),
    [
        (
            {"map": ["merge_queue"]},
            "rulesets.forgejo.map: merge_queue has no Forgejo equivalent;"
            " waive it with a reason or leave it refused",
        ),
        ({"map": ["nonsense"]}, "rulesets.forgejo.map: nonsense has no Forgejo equivalent"),
        (
            {"map": ["require_code_owner_review", "require_code_owner_review"]},
            "rulesets.forgejo.map entries must be unique",
        ),
        ({"map": [""]}, "rulesets.forgejo.map entries must be non-empty"),
        (
            {"waive": {"deletion": REASON}},
            "rulesets.forgejo.waive.deletion: not one of the rules Forgejo refuses"
            " (required_linear_history, merge_queue, required_review_thread_resolution,"
            " require_code_owner_review, require_last_push_approval, bypass_actors)",
        ),
        (
            {"waive": {"merge_queue": "too short"}},
            "rulesets.forgejo.waive.merge_queue: a reason of at least 10 characters is required",
        ),
        ({"waive": {"merge_queue": "  short   "}}, "rulesets.forgejo.waive.merge_queue"),
        ({"waive": {"merge_queue": 12345678901}}, "rulesets.forgejo.waive.merge_queue"),
        (
            {
                "map": ["require_code_owner_review"],
                "waive": {"require_code_owner_review": REASON},
            },
            "rulesets.forgejo: require_code_owner_review is both mapped and waived; choose one",
        ),
        ({"map": "merge_queue"}, "rulesets.forgejo.map must be a list of rule names"),
        ({"map": [3]}, "rulesets.forgejo.map must be a list of rule names"),
        ({"waive": ["merge_queue"]}, "rulesets.forgejo.waive must be a table"),
        ({"mapp": []}, "rulesets.forgejo has unknown keys: mapp"),
        (3, "rulesets.forgejo must be a table"),
    ],
)
def test_forgejo_profile_validation(table, message):
    with pytest.raises(ValueError, match=re.escape(message)):
        ForgejoRulesProfile.from_table(table)


def test_forgejo_profile_is_read_from_toml_in_order(tmp_path):
    profile = load(
        tmp_path,
        '[rulesets.forgejo]\nmap = ["require_last_push_approval"]\n'
        f'[rulesets.forgejo.waive]\nmerge_queue = "{REASON}"\nbypass_actors = "{REASON}"\n',
    )
    assert profile.map == ("require_last_push_approval",)
    assert profile.waive == (("merge_queue", REASON), ("bypass_actors", REASON))


def test_repository_declares_its_forgejo_profile():
    profile = InfrastructureGhConfig.load_config(ROOT).rulesets.forgejo
    assert profile.map == ForgejoRulesProfile.MAPPABLE_RULES
    waived = dict(profile.waive)
    assert set(waived) == set(ForgejoRulesProfile.REFUSED_RULES) - set(profile.map)


def test_the_refused_rules_are_the_ones_adr_0096_records():
    decisions = ROOT / "docs" / "architecture" / "decisions"
    record = next(decisions.glob("0096-*.md")).read_text(encoding="utf-8")
    for rule in ForgejoRulesProfile.REFUSED_RULES:
        assert rule in record
