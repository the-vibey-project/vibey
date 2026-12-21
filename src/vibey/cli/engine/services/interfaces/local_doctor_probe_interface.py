# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for `vibey doctor`'s local sections as doctor probes (SP-ACP, ADR-0016).

Mirrors `vibey/cli/doctor_probes.py`. Interfaces declare; they never consume. The types the
seams are declared over are imported under TYPE_CHECKING only.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.doctor_result import DoctorResult
    from vibey.cli.engine.services.interfaces.doctor_output_interface import DoctorOutputInterface


@runtime_checkable
class LocalDoctorProbeInterface(Protocol):
    """One of doctor's local sections: a `DoctorProbeInterface` that can also print what it
    found the way `vibey doctor` always printed it."""

    name: str

    async def run(self) -> tuple[DoctorResult, ...]:
        """Run the section, capturing anything it prints; never writes to stdout."""
        ...

    def show(self, out: DoctorOutputInterface, results: Sequence[DoctorResult]) -> None:
        """Print `results` through `out` exactly as the section printed them."""
        ...
