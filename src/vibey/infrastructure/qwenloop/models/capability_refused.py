# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).


class CapabilityRefused(Exception):
    """The run's capability document was refused or could not be read. The message names the
    document's path and nothing it holds; the cause is chained for a debugger."""
