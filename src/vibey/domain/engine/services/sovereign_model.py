# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The sovereign model: which weights the local loop runs, and how to name them (ADR-0099).

The sovereign default (sub-doctrine 8.a) is GPT-OSS 20B. It comes in two builds that share one
architecture and one memory footprint, so every measured capacity figure for the one holds for
the other:

- ``heretic`` -- the default. ``p-e-w/gpt-oss-20b-heretic-v2``, GPT-OSS 20B with its refusal
  direction removed by Heretic. The loop is a coding agent that must run commands, edit files and
  open pull requests; a model that declines the work it was given is a stalled loop, and vibey's
  own bounds (gates, caps, the ledger) are the safety layer, not the model's reflexes. The v2
  build is the one chosen: its KL divergence from the original is 0.1248 on its model card
  (v1: 0.96), so what it does outside refusals stays close to the model vibey was measured on.
- ``stock`` -- OpenAI's ``gpt-oss:20b`` from the Ollama library, unchanged.

The weights are Apache-2.0. The tool that made them (Heretic) is AGPL-3.0 and is NOT a runtime
dependency of vibey: only its published output is used, pulled through Ollama's Hugging Face
support.

Pure data and string rules; no I/O, no environment of its own. The caller hands in the mapping.
"""

from __future__ import annotations

import functools
from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar

from vibey.domain.engine.services.interfaces.sovereign_model_interface import (
    SovereignModelInterface,
)

if TYPE_CHECKING:
    from vibey.domain.engine.services.sovereign_models import SovereignModels


@dataclass(frozen=True, slots=True)
class SovereignModel(SovereignModelInterface):
    SOVEREIGN_MODEL_ENV: ClassVar = "VIBEY_SOVEREIGN_MODEL"

    OLLAMA_MODEL_ENV: ClassVar = "VIBEY_OLLAMA_MODEL"

    DEFAULT_VARIANT_KEY: ClassVar = "heretic"

    SOVEREIGN_FAMILY: ClassVar = "gpt-oss:20b"

    key: str
    label: str
    #: What Ollama is asked for: a library tag, or ``hf.co/<user>/<repo>:<quant>``.
    tag: str
    #: The shape both builds share, so a fit measured on one is valid for the other.
    family: str
    source: str
    license: str
    download: str
    note: str

    @classmethod
    @functools.cache
    def sovereign_models(cls) -> tuple[SovereignModel, ...]:
        return (
            SovereignModel(
                key="heretic",
                label="GPT-OSS 20B, Heretic v2",
                tag="hf.co/mradermacher/gpt-oss-20b-heretic-v2-GGUF:MXFP4_MOE",
                family=SovereignModel.SOVEREIGN_FAMILY,
                source="https://huggingface.co/p-e-w/gpt-oss-20b-heretic-v2",
                license="Apache-2.0 (weights); Heretic itself is AGPL-3.0 and is not used at runtime",
                download="12.1 GB",
                note=(
                    "Refusal direction removed (49/100 test prompts refused against 98/100 for the "
                    "original; KL divergence 0.1248). Native MXFP4, so the same footprint as stock."
                ),
            ),
            SovereignModel(
                key="stock",
                label="GPT-OSS 20B, as released",
                tag="gpt-oss:20b",
                family=SovereignModel.SOVEREIGN_FAMILY,
                source="https://ollama.com/library/gpt-oss",
                license="Apache-2.0",
                download="14 GB",
                note="OpenAI's release, unmodified. Pick it when a refusing model is the point.",
            ),
        )

    @classmethod
    @functools.cache
    def sovereign_catalog(cls) -> SovereignModels:
        from vibey.domain.engine.services.sovereign_models import SovereignModels

        return SovereignModels()

    @classmethod
    @functools.cache
    def default_sovereign_tag(cls) -> str:
        return SovereignModel.sovereign_catalog().default().tag
