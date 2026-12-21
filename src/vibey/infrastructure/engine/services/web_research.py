# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.infrastructure.engine.models.web_evidence import WebEvidence
from vibey.infrastructure.engine.models.web_fetch_error import WebFetchError
from vibey.infrastructure.engine.services.interfaces.local_first_search_interface import (
    LocalFirstSearchInterface,
)
from vibey.infrastructure.engine.services.interfaces.page_fetcher_interface import (
    PageFetcherInterface,
)
from vibey.infrastructure.engine.services.interfaces.web_research_interface import (
    WebResearchInterface,
)
from vibey.infrastructure.engine.services.research import Research


class WebResearch(WebResearchInterface):
    def __init__(
        self,
        search: LocalFirstSearchInterface,
        fetcher: PageFetcherInterface,
        *,
        results: int = 5,
        pages: int = 3,
        page_chars: int = 2500,
        total_chars: int = 7000,
    ) -> None:
        self._search = search
        self._fetcher = fetcher
        self._results = results
        self._pages = pages
        self._page_chars = page_chars
        self._total_chars = total_chars

    def query_for(self, topic: str, context: str) -> str:
        template = Research.QUERY_TEMPLATES.get(topic, "{context} {topic}")
        words = Research._SPACE.sub(" ", topic.replace("-", " ").replace("_", " ")).strip()
        return template.format(context=Research.clean_context(context), topic=words).strip()

    def research(self, topic: str, context: str) -> WebEvidence | None:
        """Evidence for `topic` about `context`, or None when nothing usable was found.

        Raises `WebSearchError` when no backend answered: that is a different fact from finding
        nothing, and the caller says which."""
        query = self.query_for(topic, context)
        answer = self._search.answer(query, self._results)
        hits = answer.hits
        pieces: list[str] = []
        urls: list[str] = []
        for hit in hits:
            if len(pieces) >= self._pages:
                break
            try:
                page = self._fetcher.fetch(hit.url, max_chars=self._page_chars)
            except WebFetchError:
                continue
            pieces.append(f"Source: {page.url}\nTitle: {page.title or hit.title}\n\n{page.text}")
            urls.append(page.url)
        if not pieces:
            for hit in hits[: self._pages]:
                if hit.snippet:
                    pieces.append(f"Source: {hit.url}\nTitle: {hit.title}\n\n{hit.snippet}")
                    urls.append(hit.url)
        if not pieces:
            return None
        shown = ", ".join(urls[:3]) + (" and more" if len(urls) > 3 else "")
        body = "\n\n---\n\n".join(pieces)[: self._total_chars]
        backend = (
            "brave, the backup: local SearXNG unavailable"
            if answer.backend == "brave"
            else answer.backend
        )
        return WebEvidence(
            title=f"Web research: {topic}",
            source=f"web search ({backend}): {shown}",
            content=f"{Research.BANNER}\n\n{body}",
            query=query,
        )
