# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One ACP session's turn, cancel and permission state (SP-ACP, review focus 2).

A prompt turn begins once and ends with exactly one stop reason. A `session/cancel` that
arrives in the same read as the prompt, while a permission request is out, or after the turn
finished must each end the way the protocol says: `cancelled` when the cancel belongs to that
turn, every pending permission resolved locally, and the next turn untouched. This class is
that rule and nothing else: no I/O, no clock, no async. Declared by
`interfaces/session_state_interface.py`.
"""

from vibey.domain.engine.models.vibey_error import VibeyError


class TurnAlreadyRunning(VibeyError):
    """A prompt turn began while another was still active on the same session."""
