# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from vibey.application.qwenloop.services.storm import Storm
from vibey.domain.qwenloop.models.repo_item import RepoItem


def test_build_plan_reports_unavailable_backlog_sections() -> None:
    plan = Storm.build_plan(repo="widgets", issues=None, pull_requests=None, author="A Author")
    assert "# qwenstorm plan for widgets" in plan
    assert "### Open issues\n(none, or issues disabled)\n" in plan
    assert "### Open PRs\n(none)\n" in plan
    assert "## Completion" in plan
    assert "Never emit the completion marker after inspection\nalone." in plan
    assert "## Convergence-Driven Development (CDD)" in plan
    assert "CONVERGING, NEUTRAL,\nor DIVERGING" in plan
    assert "overall project vision" in plan
    assert "alive in the digital realm" in plan
    assert "World Wide Web" in plan


def test_build_plan_renders_empty_backlog_as_blank() -> None:
    plan = Storm.build_plan(repo="widgets", issues=[], pull_requests=[], author="A Author")
    assert "### Open issues\n\n### Open PRs\n" in plan
    assert "Work every open issue and PR below locally" in plan
    assert "never push, create a pull request, mutate GitHub" in plan
    assert "plain-text final fence, never a tool" in plan
    assert "The tracked repository is the authority" in plan
    assert "levels, trajectory, composition, and delivery" in plan
    assert "software chemical structure" in plan
    assert "molecule-level properties" in plan
    assert "composition" in plan


def test_build_plan_renders_items_with_indented_multiline_bodies() -> None:
    issues = [
        RepoItem(number=7, title="later", body="later body"),
        RepoItem(number=1, title="fix it", body="line one\nline two"),
    ]
    pull_requests = [RepoItem(number=7, title="a pr", body="")]
    plan = Storm.build_plan(
        repo="widgets", issues=issues, pull_requests=pull_requests, author="Author"
    )
    assert "- #1 fix it\n\n  line one\n  line two\n" in plan
    assert plan.index("- #1 fix it") < plan.index("- #7 later")
    assert "- #7 a pr\n\n  \n" in plan


def test_build_item_plans_keeps_fetch_failures_in_one_diagnostic_plan() -> None:
    plans = Storm.build_item_plans(repo="widgets", issues=None, pull_requests=[], author="Author")
    assert [label for label, _plan in plans] == ["backlog"]


def test_build_item_plans_splits_sorted_issues_and_pull_requests() -> None:
    plans = Storm.build_item_plans(
        repo="widgets",
        issues=[
            RepoItem(number=7, title="later", body=""),
            RepoItem(number=1, title="first", body=""),
        ],
        pull_requests=[RepoItem(number=4, title="pr", body="")],
        author="Author",
    )
    assert [label for label, _plan in plans] == ["issue#1", "issue#7", "pr#4"]
    assert all("## Completion" in plan for _label, plan in plans)


def test_build_item_plans_returns_no_plans_for_empty_successful_fetch() -> None:
    assert (
        Storm.build_item_plans(repo="widgets", issues=[], pull_requests=[], author="Author") == []
    )


def test_build_plan_includes_tracked_repository_context() -> None:
    plan = Storm.build_plan(
        repo="widgets",
        issues=[],
        pull_requests=[],
        author="Author",
        repository_context="- tracked manifests: pyproject.toml\n- no tracked Go manifest",
    )
    assert "- tracked manifests: pyproject.toml" in plan
    assert "- no tracked Go manifest" in plan


_RULES_HEADING = "## Lane editing rules (read before changing any file)"


def test_the_plan_carries_the_lane_editing_rules_between_the_protocol_and_the_grounding() -> None:
    plan = Storm.build_plan(repo="widgets", issues=[], pull_requests=[], author="Author")
    assert plan.count(_RULES_HEADING) == 1
    assert plan.index("## Convergence-Driven Development (CDD)") < plan.index(_RULES_HEADING)
    assert plan.index(_RULES_HEADING) < plan.index("### Repository grounding")
    assert "`edit_file`" in Storm.LANE_EDITING_RULES
    assert "`write_file`" in Storm.LANE_EDITING_RULES
    assert "Made with" not in Storm.LANE_EDITING_RULES
    assert "src/vibey" not in Storm.LANE_EDITING_RULES


def test_the_lane_editing_rules_can_be_replaced_or_dropped() -> None:
    replaced = Storm.build_plan(
        repo="widgets", issues=[], pull_requests=[], author="A", editing_rules="## Mine\n"
    )
    assert "## Mine\n" in replaced
    assert _RULES_HEADING not in replaced
    dropped = Storm.build_plan(
        repo="widgets", issues=[], pull_requests=[], author="A", editing_rules=""
    )
    assert _RULES_HEADING not in dropped
    assert f"{Storm._CDD_PROTOCOL}\n### Repository grounding" in dropped


def test_every_item_plan_carries_the_rules_it_was_given() -> None:
    issues = [RepoItem(number=1, title="a", body=""), RepoItem(number=2, title="b", body="")]
    pull_requests = [RepoItem(number=3, title="c", body="")]
    plans = Storm.build_item_plans(
        repo="widgets", issues=issues, pull_requests=pull_requests, author="A"
    )
    assert [plan.count(_RULES_HEADING) for _label, plan in plans] == [1, 1, 1]
    mine = Storm.build_item_plans(
        repo="widgets",
        issues=issues,
        pull_requests=pull_requests,
        author="A",
        editing_rules="## Mine\n",
    )
    assert all("## Mine\n" in plan and _RULES_HEADING not in plan for _label, plan in mine)
    unavailable = Storm.build_item_plans(
        repo="widgets", issues=None, pull_requests=None, author="A", editing_rules="## Mine\n"
    )
    assert "## Mine\n" in unavailable[0][1]
