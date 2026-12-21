# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for applying a run's capability snapshot to the local runner (SP-LOOPS Phase 5,
Task 8; R3, R8, R9, R12)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.capabilities.runners.models.listing_text import ListingText
    from vibey.capabilities.runners.services.interfaces.skill_shelf_interface import (
        SkillShelfInterface,
    )
    from vibey.capabilities.runners.services.interfaces.snapshot_document_interface import (
        SnapshotDocumentInterface,
    )


@runtime_checkable
class LoadedCapabilitiesInterface(Protocol):
    """What one run is given from its snapshot."""

    document: SnapshotDocumentInterface

    shelf: SkillShelfInterface

    prompt: str

    listing_form: ListingText.ListingForm

    instruction_files: tuple[str, ...]

    notices: tuple[str, ...]

    def event(self) -> dict[str, object]:
        """The `capabilities.applied` event: the digest, counts, the listing's form, the names
        of the inlined files and the notices. Never a file's text, never an environment value."""
        ...
