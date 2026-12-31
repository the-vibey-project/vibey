# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The repository layout DECOMPOSE is given, so planned paths are not guesses."""

from vibey.domain.engine.services.repository_layout import RepositoryLayout


def test_each_directory_is_listed_with_the_files_it_holds() -> None:
    described = RepositoryLayout().describe(
        ["mobile/app/feed.tsx", "README.md", "mobile/app/dating.tsx"]
    )

    assert described == "./ README.md\nmobile/app/ dating.tsx feed.tsx"


def test_a_crowded_directory_says_how_many_it_left_out() -> None:
    described = RepositoryLayout().describe([f"a/{n:02d}.py" for n in range(30)], per_directory=2)

    assert described == "a/ 00.py 01.py (+28 more)"


def test_a_layout_past_its_budget_says_how_many_directories_it_left_out() -> None:
    described = RepositoryLayout().describe([f"d{n}/x.py" for n in range(9)], limit=20)

    assert described == "d0/ x.py\nd1/ x.py\n(+7 directories not listed)"


def test_nothing_tracked_describes_nothing() -> None:
    assert RepositoryLayout().describe([]) == ""
