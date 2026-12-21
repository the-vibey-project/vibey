# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from html.parser import HTMLParser

from vibey.infrastructure.engine.services.interfaces.text_extractor_interface import (
    TextExtractorInterface,
)


class _TextExtractor(HTMLParser, TextExtractorInterface):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title = ""
        self._parts: list[str] = []
        self._skip = 0
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        from vibey.infrastructure.engine.services.fetch import Fetch

        if tag == "title":
            self._in_title = True
        elif tag in Fetch._SKIPPED:
            self._skip += 1
        elif tag in Fetch._BLOCKS:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        from vibey.infrastructure.engine.services.fetch import Fetch

        if tag == "title":
            self._in_title = False
        elif tag in Fetch._SKIPPED:
            self._skip = max(self._skip - 1, 0)
        elif tag in Fetch._BLOCKS:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data
        elif not self._skip:
            self._parts.append(data)

    def text(self) -> str:
        from vibey.infrastructure.engine.services.fetch import Fetch

        joined = "".join(self._parts)
        lines = (Fetch._BLANKS.sub(" ", line).strip() for line in joined.splitlines())
        return Fetch._LINES.sub("\n\n", "\n".join(lines)).strip()
