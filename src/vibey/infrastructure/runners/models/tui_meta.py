# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The metaclass of a Textual widget that also implements an interface (a Protocol)."""

from __future__ import annotations

from typing import Protocol

from textual.app import App


class TuiMeta(type(App), type(Protocol)):  # type: ignore[misc]
    """Joins Textual's message-pump metaclass with the one `typing.Protocol` brings.

    A Protocol installs a no-op `__init__` that ends the cooperative `super().__init__()` chain, and
    with Textual's `Generic` base the Protocol lands between `App` and `DOMNode`. Every interface a
    widget names therefore gets a pass-through `__init__` so `DOMNode.__init__` still runs.
    """

    def __init__(
        cls, name: str, bases: tuple[type, ...], namespace: dict[str, object], **kwargs: object
    ) -> None:
        super().__init__(name, bases, namespace, **kwargs)
        for base in bases:
            init = vars(base).get("__init__")
            if (
                getattr(base, "_is_protocol", False)
                and getattr(init, "__name__", "") == "_no_init_or_replace_init"
            ):
                type.__setattr__(
                    base,
                    "__init__",
                    lambda self, *args, _b=base, **kw: super(_b, self).__init__(*args, **kw),
                )
