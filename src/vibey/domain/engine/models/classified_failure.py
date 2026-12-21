# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING, ClassVar

from vibey.domain.engine.models.failure_class import FailureClass

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.vibey_error import VibeyError


class ClassifiedFailure(VibeyError):
    """A failure that already knows which `FailureClass` it is.

    The worker records any other exception a handler raises as `FailureClass.VIBEY` --
    our own bug. That is the right default and the wrong answer for a failure whose cause
    is known at the point it is raised: a model that ran out of output budget, or one
    that answered in the wrong shape, is not a bug in vibey, and an operator reading the
    exhausted-attempts gate needs to be told which it was. Subclasses name their class.
    """

    failure_class: ClassVar[FailureClass] = FailureClass.VIBEY
