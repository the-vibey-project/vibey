# 0129 — The default local model is chosen by measurement and recorded with its evidence: GPT-OSS 20B on Ollama, for this era

**Status:** proposed — needs operator ratification · **Date:** 2026-12-25 ·
**Cites:** sub-doctrines 8.d, 8.a, 10.f, 12.c · **Related:** ADR-0027, ADR-0038, ADR-0064, ADR-0093, ADR-0099 ·
**Issue:** [#526](https://github.com/the-vibey-project/vibey/issues/526) · **Evidence:** `develop` at `dea036e7d` and 8.d's recorded measurement

**Owes:** nothing new as conduct. The rule is 8.d, which is ratified (`docs/governance/doctrines.md:322`); this record is its mechanism (ADR-0020). Its designation paragraph is the one part written to be replaced by a ratified amendment.

## Context

8.d records the measurement behind the era's default, on an M5 with 24 GB: one ten-turn agent session ran in 86 seconds with a 131,072-token context in 13.1 GB on Ollama, against 215 seconds at 32,768 tokens for the previous default, Qwen2.5-Coder-14B on llama.cpp. A live storm lane on the new default averaged about thirteen seconds a turn.

## Decision

1. An install that configures nothing uses a build of GPT-OSS 20B served by Ollama. Which build is ADR-0099's subject: it proposes Heretic v2, and the code already follows it (`src/vibey/domain/engine/services/sovereign_model.py`); `stock` (`gpt-oss:20b`) is the other declared build. Some vibey-gh defaults still name stock `gpt-oss:20b` (`src/vibey/infrastructure/gh/models/pr_automation_fallback_config.py:38`).
2. Where the model does not fit the machine, the catalogue's default for that machine's tier applies. Between otherwise comparable models the freer licence wins (8.a, 8.d). RAM-tiered defaults across the supported families are [#383](https://github.com/the-vibey-project/vibey/issues/383), open.
3. The catalogue names, for each model, its artifacts, its licence, the evidence behind the choice and the date (`src/vibey/domain/qwenloop/services/catalogue.py`). It also says what is unverified: GPT-OSS 20B's llama.cpp weights have not been load-tested there, so 8.d's "runs on both backends" is not yet shown for the default.
4. The evidence should come from a repeatable bench. A bench that replays a fixed ten-turn session ([#666](https://github.com/the-vibey-project/vibey/issues/666)) and appends dated results to the tree ([#667](https://github.com/the-vibey-project/vibey/issues/667)) is filed and open.
5. Replacing the default is a ratified amendment of 8.d's designation paragraph, with its evidence and date, followed by the catalogue and the code defaults. The displaced model stays supported until nothing depends on it.

## Consequences

- A default install downloads a model of the size the sovereign catalogue declares (about 12 to 14 GB, ADR-0099) and needs memory to hold it.
- The model is pulled only when asked: `vibey install --model`.
- The 8.d measurement was taken on stock GPT-OSS 20B. It is not a measurement of the Heretic build, and ADR-0099 carries that build's own case.

## Alternatives rejected

- **Keeping Qwen2.5-Coder-14B:** measured slower, at a quarter of the context.
- **Choosing by leaderboard:** 8.d says which models are best is recorded with its evidence, not asserted (10.f).
- **A paid model as the local default:** 8.a.
