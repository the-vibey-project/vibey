# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.capabilities.runners.models.listing_text import ListingText
from vibey.capabilities.runners.services.interfaces.skill_shelf_interface import SkillShelfInterface
from vibey.capabilities.runners.services.interfaces.snapshot_document_interface import (
    SnapshotDocumentInterface,
)
from vibey.infrastructure.qwenloop.services.interfaces.loaded_capabilities_interface import (
    LoadedCapabilitiesInterface,
)


@dataclass(frozen=True, slots=True)
class LoadedCapabilities(LoadedCapabilitiesInterface):
    """Declared by `interfaces/capability_loader_interface.py::LoadedCapabilitiesInterface`."""

    document: SnapshotDocumentInterface
    shelf: SkillShelfInterface
    prompt: str
    listing_form: ListingText.ListingForm
    instruction_files: tuple[str, ...]
    notices: tuple[str, ...]

    def event(self) -> dict[str, object]:
        skills = sum(1 for entry in self.shelf.entries if entry.kind == "skill")
        return {
            "type": "capabilities.applied",
            "digest": self.document.digest,
            "plugins": len(self.document.plugin_dirs),
            "skills": skills,
            "commands": len(self.shelf.entries) - skills,
            "mcp_servers": len(self.document.mcp_servers),
            "listing": self.listing_form,
            "instruction_files": list(self.instruction_files),
            "notices": list(self.notices),
        }
