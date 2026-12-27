# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Emit a quoted passage with its attribution and licence attached (issue #1610)."""

from dataclasses import asdict

from vibey.domain.engine.models.quoted_passage import QuotedPassage
from vibey.domain.engine.services.interfaces.quoted_passage_renderer_interface import (
    QuotedPassageRendererInterface,
)


class QuotedPassageRenderer(QuotedPassageRendererInterface):
    """The one string holds both the quotation and its credit, so a budget that measures it
    counts the attribution and can only take or drop the two together."""

    def markdown(self, passage: QuotedPassage) -> str:
        # Every line is quoted: source text is data, and cannot pose as the credit below it.
        quoted = "\n".join(f"> {line}".rstrip() for line in passage.text.splitlines())
        return (
            f"{quoted}\n\n"
            f"Source: {passage.source}, article {passage.article_id},"
            f" revision {passage.revision}. URL: {passage.url}. Licence: {passage.licence}."
        )

    def record(self, passage: QuotedPassage) -> dict[str, str]:
        return asdict(passage)
