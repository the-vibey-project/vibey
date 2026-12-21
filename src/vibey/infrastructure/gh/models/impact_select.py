# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations


class ImpactSelect:
    """Which tests can a change affect? The answer, with the reasons, and FULL for any doubt.

    This is the decision and nothing else: it changes no hook, no workflow and no required check,
    and it skips nothing by itself. A skipped check passes on GitHub, so, as `ci-areas` does, every
    doubt widens to the whole suite and never narrows:

    - a map that is missing, unreadable, from another schema, built from a dirty tree, or built at
      a commit that is not an ancestor of the base describes some other code, so it is not used;
    - a changed `conftest.py`, `pyproject.toml`, lock file, coverage config, hook config, workflow
      or migration (the declared `full` paths) can change what EVERY test does;
    - a helper, fixture, fake or data file under the test tree is imported by tests the map cannot
      see, so it selects everything;
    - a source file the map has never seen, a test file outside the suite the map covers, and any
      file that is neither source, test nor declared inert are all "unknown", so they select
      everything. A NEW source file is the one deliberate exception (it is unseen by definition):
      it selects the tests whose text names it, and `[select] new_source_is_full = true` turns even
      that off.

    What every selection also carries: the `always` paths (`tests/meta` and the architecture
    guards), because they are the guards against drift. A changed test file selects itself, and a
    deleted source file selects the tests that covered it.
    """

    _REASON_CAP = 20
