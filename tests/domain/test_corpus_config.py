# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`[design.corpus]`, the source catalogue and what counts as shadow evidence (ADR-0141)."""

from typing import Any

import pytest

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.corpus_mode import CorpusMode
from vibey.domain.engine.models.corpus_source import CorpusSource
from vibey.domain.engine.models.design_config import DesignConfig
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.services.corpus_catalogue import CorpusCatalogue
from vibey.domain.engine.services.shadow_evidence import ShadowEvidence


def test_the_corpus_is_off_unless_declared() -> None:
    assert DesignConfig.from_data({}).corpus.mode is CorpusMode.OFF
    declared = DesignConfig.from_data(
        {
            "design": {
                "corpus": {
                    "mode": "shadow",
                    "index": "~/w.sqlite3",
                    "max_passages": 3,
                    "budget_chars": 900,
                    "disk_headroom": 2,
                    "disk_reserve_bytes": 0,
                }
            }
        }
    ).corpus
    assert (declared.mode, declared.index) == (CorpusMode.SHADOW, "~/w.sqlite3")
    assert (declared.max_passages, declared.budget_chars) == (3, 900)
    assert (declared.disk_headroom, declared.disk_reserve_bytes) == (2.0, 0)


@pytest.mark.parametrize(
    "table",
    [
        {"modes": "shadow"},
        {"mode": "inject"},
        {"mode": True},
        {"index": 1},
        {"max_passages": 0},
        {"max_passages": True},
        {"budget_chars": 100_000},
        {"disk_headroom": 0.5},
        {"disk_headroom": "4"},
        {"disk_headroom": float("inf")},
        {"disk_reserve_bytes": -1},
        {"disk_reserve_bytes": 1.5},
    ],
)
def test_a_malformed_corpus_table_is_refused(table: dict[str, Any]) -> None:
    with pytest.raises(ConfigError, match="design.corpus"):
        DesignConfig.from_data({"design": {"corpus": table}})


def test_wikipedia_records_attribution_and_share_alike_and_grokipedia_is_refused() -> None:
    wikipedia = CorpusCatalogue().terms(CorpusSource.WIKIPEDIA)
    grokipedia = CorpusCatalogue().terms(CorpusSource.GROKIPEDIA)

    assert wikipedia.copy_permitted and wikipedia.share_alike
    assert wikipedia.contributors == "Wikipedia contributors"
    assert not grokipedia.copy_permitted and "operator decides" in grokipedia.refusal


def test_only_a_corpus_packet_artifact_is_shadow_evidence() -> None:
    shadow = ShadowEvidence()
    packet = {"artifact_type": ShadowEvidence.CORPUS_PACKET}

    assert shadow.is_shadow(EventKind.ARTIFACT_PRODUCED, packet)
    assert not shadow.is_shadow(EventKind.TRANSCRIPT_RECORDED, packet)
    assert not shadow.is_shadow(EventKind.ARTIFACT_PRODUCED, {"title": "research"})
