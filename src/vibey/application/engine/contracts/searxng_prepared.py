# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SearxngPrepared:
    """How the download and the files went. `detail` is said to the person; a runtime's own text
    in it is the machine's, so an editor gets it through `UntrustedTextInterface`.
    `still_running` is a pull that overran its bound and could not be confirmed stopped."""

    ok: bool
    detail: str
    still_running: bool = False
