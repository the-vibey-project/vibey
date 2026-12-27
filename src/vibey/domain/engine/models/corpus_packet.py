# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from dataclasses import dataclass

from vibey.domain.engine.models.corpus_passage import CorpusPassage


@dataclass(frozen=True, slots=True)
class CorpusPacket:
    """The cited passages one query drew from the local corpus, within its budget."""

    query_sha256: str
    passages: tuple[CorpusPassage, ...]
    dump_date: str
    retrieval_latency_ns: int

    def to_payload(self) -> dict[str, object]:
        return {
            "query_sha256": self.query_sha256,
            "dump_date": self.dump_date,
            "retrieval_latency_ns": self.retrieval_latency_ns,
            "passages": [passage.to_payload() for passage in self.passages],
        }
