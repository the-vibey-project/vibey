# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""git refused while the working tree was being digested (issue #451)."""


class WorkingTreeDigestError(RuntimeError):
    """A git command failed after the work tree was found; the message carries its stderr."""
