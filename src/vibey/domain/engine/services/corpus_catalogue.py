# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The sources a corpus may name, and what each one's published terms allow (ADR-0141)."""

from typing import Final

from vibey.domain.engine.models.corpus_source import CorpusSource
from vibey.domain.engine.models.corpus_terms import CorpusTerms
from vibey.domain.engine.services.interfaces.corpus_catalogue_interface import (
    CorpusCatalogueInterface,
)


class CorpusCatalogue(CorpusCatalogueInterface):
    """Declared by `CorpusCatalogueInterface`."""

    TERMS: Final = {
        CorpusSource.WIKIPEDIA: CorpusTerms(
            source=CorpusSource.WIKIPEDIA,
            copy_permitted=True,
            terms_url="https://dumps.wikimedia.org/legal.html",
            licence="CC BY-SA 4.0",
            licence_url="https://creativecommons.org/licenses/by-sa/4.0/",
            share_alike=True,
            contributors="Wikipedia contributors",
            host_suffix=".wikipedia.org",
        ),
        CorpusSource.GROKIPEDIA: CorpusTerms(
            source=CorpusSource.GROKIPEDIA,
            copy_permitted=False,
            terms_url="https://x.ai/legal/terms-of-service",
            refusal=(
                "Grokipedia's terms have not been shown to allow local copying, so vibey has "
                "no downloader or importer for it (ADR-0141); the operator decides"
            ),
        ),
    }

    def terms(self, source: CorpusSource) -> CorpusTerms:
        return self.TERMS[source]
