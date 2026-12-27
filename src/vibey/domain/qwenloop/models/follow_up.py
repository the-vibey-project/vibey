# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FollowUp:
    """A person's message for a running run, sent with `qwenloop prompt`.

    `id` is the control file's name without `.json`: the time it was sent, then a random
    part, so follow-ups sort in the order they were sent.
    """

    id: str
    text: str
