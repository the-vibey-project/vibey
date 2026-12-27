# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.qwenloop.models.model_entry import ModelEntry
from vibey.domain.qwenloop.services.catalogue import Catalogue
from vibey.domain.qwenloop.services.interfaces.model_catalogue_interface import (
    ModelCatalogueInterface,
)


class ModelCatalogue(ModelCatalogueInterface):
    """The pinned model catalogue as data."""

    def __init__(self, entries: tuple[ModelEntry, ...] | None = None) -> None:
        if entries is None:
            entries = Catalogue.catalogue()
        seen_names: set[str] = set()
        seen_tags: set[str] = set()
        for entry in entries:
            if entry.name in seen_names:
                raise ValueError(f"duplicate catalogue entry name: {entry.name}")
            seen_names.add(entry.name)

            if entry.ollama is not None:
                tag = entry.ollama.tag
                if tag in seen_tags:
                    raise ValueError(f"duplicate Ollama tag in the catalogue: {tag}")
                seen_tags.add(tag)

            if entry.ollama is None and entry.gguf is None:
                raise ValueError(
                    f"catalogue entry {entry.name} pins neither an Ollama tag nor a GGUF"
                )

        self._entries = entries
        self._by_name = {entry.name: entry for entry in entries}
        self._by_tag = {entry.ollama.tag: entry for entry in entries if entry.ollama is not None}

    def entries(self) -> tuple[ModelEntry, ...]:
        """Every model entry in the catalogue, in declared order."""
        return self._entries

    def get(self, name: str) -> ModelEntry:
        """Lookup an entry by name or raise KeyError listing known entries."""
        if name in self._by_name:
            return self._by_name[name]
        known = ", ".join(sorted(self._by_name))
        raise KeyError(f"unknown catalogue entry {name!r}; known: {known}")

    def by_ollama_tag(self, tag: str) -> ModelEntry | None:
        """Lookup an entry by its Ollama tag, or None if unknown."""
        return self._by_tag.get(tag)
