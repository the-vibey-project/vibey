# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `vibey worker --auto-accept-design` says on stderr."""

from uuid import uuid4

from vibey.application.engine.contracts.design_auto_accept_report import DesignAutoAcceptReport
from vibey.cli.engine.services.design_auto_accept_support import DesignAutoAcceptSupport


def test_a_sweep_with_nothing_new_says_nothing_and_one_with_news_says_it_once() -> None:
    quiet = DesignAutoAcceptReport(project_id=uuid4())
    news = DesignAutoAcceptReport(project_id=uuid4(), message="waiting for 2 DESIGN job(s)")

    assert DesignAutoAcceptSupport.auto_accept_design_lines(quiet) == []
    assert DesignAutoAcceptSupport.auto_accept_design_lines(news) == [
        "auto-accept-design: waiting for 2 DESIGN job(s)"
    ]


def test_the_startup_line_says_what_the_flag_will_do() -> None:
    plain = DesignAutoAcceptSupport.auto_accept_design_startup_line(None)
    imported = DesignAutoAcceptSupport.auto_accept_design_startup_line("/x/spec.json")

    assert "accepting the synthesized spec" in plain
    assert "importing /x/spec.json first" in imported
    for line in (plain, imported):
        assert "once DESIGN has settled" in line and "visual stage is declined" in line
