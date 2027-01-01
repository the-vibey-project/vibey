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


def test_a_long_layout_names_fewer_files_before_it_drops_a_directory() -> None:
    """Selah #50: the list was cut alphabetically, so the planner never saw mobile/app/
    and invented the names of its screens."""
    paths = [f"backend/d{d:02d}/module_{n:02d}.py" for d in range(20) for n in range(20)]
    paths.append("mobile/app/nearby.tsx")

    described = RepositoryLayout().describe(paths, limit=1500)

    assert "mobile/app/ nearby.tsx" in described
    assert "backend/d19/ module_00.py" in described
    assert "not listed" not in described
    assert len(described) <= 1500


def test_when_names_cannot_all_fit_the_deepest_directories_are_left_out() -> None:
    described = RepositoryLayout().describe(["a/b/c/d/x.py", "a/b/c/y.py", "z/x.py"], limit=24)

    assert described == "a/b/c/ y.py\nz/ x.py\n(+1 directories not listed)"


def test_a_whole_repository_of_ordinary_size_fits_the_default_budget() -> None:
    paths = [f"d{d:03d}/some_module_name_{n}.py" for d in range(200) for n in range(8)]

    assert "not listed" not in RepositoryLayout().describe(paths)
