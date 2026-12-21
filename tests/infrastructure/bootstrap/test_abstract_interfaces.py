"""The bootstrap context's abstract interfaces: abstract, complete, and inert when un-overridden.

Each interface is an ABC whose methods are declared abstract with a documented body that does
nothing. A concrete class that only delegates to ``super()`` must therefore be instantiable once
every method is overridden, and each documented default must be a no-op returning ``None``.
"""

from __future__ import annotations

import inspect
from typing import Any

import pytest

from vibey.infrastructure.bootstrap.repositories.interfaces.enhanced_config_repository_interface import (  # noqa: E501
    EnhancedConfigRepositoryInterface,
)
from vibey.infrastructure.bootstrap.repositories.interfaces.secrets_repository_interface import (
    SecretsRepositoryInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.application_bootstrap_interface import (
    ApplicationBootstrapInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.bootstrap_logger_interface import (
    BootstrapLoggerInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.telemetry_manager_interface import (
    TelemetryManagerInterface,
)

INTERFACES = [
    EnhancedConfigRepositoryInterface,
    SecretsRepositoryInterface,
    ApplicationBootstrapInterface,
    BootstrapLoggerInterface,
    TelemetryManagerInterface,
]


def _delegating_subclass(interface: type) -> type:
    """A concrete subclass overriding every abstract method with one calling ``super()``."""
    namespace: dict[str, Any] = {}
    for name in interface.__abstractmethods__:
        static = inspect.getattr_static(interface, name)
        if isinstance(static, classmethod):

            def _cls_method(cls: type, *args: Any, _name: str = name) -> Any:
                return getattr(super(sub, cls), _name)(*args)

            namespace[name] = classmethod(_cls_method)
        else:

            def _method(self: Any, *args: Any, _name: str = name) -> Any:
                return getattr(super(sub, self), _name)(*args)

            namespace[name] = _method
    sub = type(f"Delegating{interface.__name__}", (interface,), namespace)
    return sub


def _placeholder_args(interface: type, name: str) -> tuple[Any, ...]:
    function = inspect.getattr_static(interface, name)
    function = function.__func__ if isinstance(function, classmethod) else function
    params = [
        p
        for p in inspect.signature(function).parameters.values()
        if p.name not in {"self", "cls"} and p.default is inspect.Parameter.empty
    ]
    return tuple(None for _ in params)


@pytest.mark.parametrize("interface", INTERFACES, ids=lambda i: i.__name__)
class TestAbstractInterface:
    def test_cannot_be_instantiated_directly(self, interface: type) -> None:
        with pytest.raises(TypeError, match="abstract"):
            interface()

    def test_a_partial_implementation_is_refused(self, interface: type) -> None:
        names = sorted(interface.__abstractmethods__)
        assert len(names) >= 2
        partial = type("Partial", (interface,), {n: lambda self, *a, **k: None for n in names[1:]})
        with pytest.raises(TypeError, match=names[0]):
            partial()

    def test_every_documented_default_is_a_noop(self, interface: type) -> None:
        sub = _delegating_subclass(interface)
        target: Any = sub() if sub.__abstractmethods__ == frozenset() else None
        assert target is not None
        for name in sorted(interface.__abstractmethods__):
            result = getattr(target, name)(*_placeholder_args(interface, name))
            assert result is None, f"{interface.__name__}.{name} default must be inert"
