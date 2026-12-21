# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.capabilities.runners.services.bundle_spec import BundleSpec


@dataclass(frozen=True, slots=True)
class TrustedLoopsBundle:
    """The loop capability bundle as the person grants it, and what a project tried to say.

    ``bundle`` is the person's own `[loops]` narrowed by the project's `disable`. ``notices``
    names every other `[loops]` key a project carried: each was dropped, never applied, and the
    person is told so rather than left to wonder (ADR-0101, SP-LOOPS Task 3)."""

    bundle: BundleSpec
    notices: tuple[str, ...] = ()
