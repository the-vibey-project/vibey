# 0122 — The ledger segment codec, chunk size, content address and hash walk

**Status:** proposed — needs operator ratification · **Date:** 2026-12-25 ·
**Cites:** sub-doctrines 7.a (`docs/governance/doctrines.md:74`), 7.c (`:84`), 8.g (`:402`), 8.h (`:412`), 9.b (`:506`), 10.a (`:560`), 10.e (`:592`), 10.f (`:594`), 12.c (`:656`); ADR-0003, ADR-0004, ADR-0017 ·
**Issue:** [#772](https://github.com/the-vibey-project/vibey/issues/772), from #114

## Context

The ledger has a tier manager and a segment type, but no segment format, no chunk rule and no measurement to choose one by. Read at this commit:

- One codec exists, `ZlibCodec` at level 9 (`src/vibey/infrastructure/engine/services/zlib_codec.py:23`).
- `TierManager` compresses **each record on its own** (`src/vibey/infrastructure/engine/services/tier_manager.py:59`), encoded as sorted compact JSON (`:107-109`). A record compressed alone shares no history with its neighbours.
- Its only store adapter is in memory (`src/vibey/infrastructure/engine/repositories/in_memory_ledger_tier_store.py:21`), and nothing in `src/vibey` constructs a `TierManager`. No tier is running anywhere.
- `LedgerSegment` already names a range, a `codec`, a `digest` of the stored bytes and the `data` (`src/vibey/domain/engine/services/ledger_segment.py:14-20`; `seal` computes the digest at `:41`). The store port does not take it yet (`interfaces/ledger_tier_store_interface.py`), and no migration creates a segment table; the next free migration is `0025`.
- `TierConfig` counts records: `standard_n` raw, `mid_tier_n` compressed, then the archive (`src/vibey/domain/engine/models/tier_config.py:20-23`).
- The record line is `LedgerLines.encode` (`src/vibey/infrastructure/engine/services/ledger_lines.py:40-41`).
- The chain is derived, not stored. A range `a..b` is identified by `link(a-1)` and `link(b)`, and "a chunk manifest that records the two links per chunk is the whole of the integration" (`src/vibey/domain/engine/services/ledger_chain.py:20-26`; `link` at `:82`, `verify` at `:118`).
- `digest_range` is one sequential SHA-256 over every event's `seq` and `digest` (`src/vibey/domain/engine/services/ledger.py:104-111`); R6 of the no-loss gate depends on it (`src/vibey/domain/engine/services/noloss.py:156`).

Command facts, run on macOS at this commit:

- **C1.** `uv run python -c "import sys; print(sys.version)"` prints 3.12.13; `uv run python -c "import compression.zstd"` raises `ModuleNotFoundError`. The floor is `>=3.12` (`pyproject.toml:13`).
- **C2.** `zlib` (1.2.12 here), `lzma` and `bz2` import from the standard library.
- **C3.** `uv.lock` holds no `zstandard`, `backports.zstd`, `lz4` or `brotli` package.
- **C4.** Every record line carries its `project_id`, `event_id` and `seq`, so two sealed chunks are byte-identical only when the same range is sealed twice. Dedupe here can only mean that a replayed seal is a no-op (`LedgerSegment.same_seal`, `ledger_segment.py:58`). It saves no space across different records.
- **C5.** `digest_range` cannot be combined from per-chunk digests. Computing R6 over a tiered range needs every `(seq, digest)` pair, from the decompressed records or from a manifest.

This record states no ratio, speed or size: none has been measured.

## Options considered

**Codec.** Standard library: zlib levels 6 and 9, lzma presets 6 and 9 extreme, bz2 level 9. Dependencies: zstd levels 3, 19 and 22, with and without a dictionary (`zstandard` or `backports.zstd` until the floor reaches 3.14, then `compression.zstd`), lz4, brotli. A dependency is a party who can be pressured (10.a) and a second codec beside the family's (10.e). A dictionary is also an artifact that must be kept for as long as any segment it wrote. PostgreSQL's own TOAST compression (`pglz`, `lz4`) applies to the raw tier's columns, not to segment bytes, and is left to the server's configuration.

**Chunk rule.** (i) A fixed record count aligned to seq: segment `k` holds `k*W+1 .. (k+1)*W`. A replayed rotation seals the same bytes. Segment size varies with payload size. (ii) A target byte size: even sizes, but the boundary depends on every earlier record and on the codec. (iii) One chunk per rotation run: boundaries depend on when the run happened, so a replay after a crash can seal an overlapping range.

**Content address.** SHA-256 of the stored bytes (today's `digest`) proves the bytes without decompressing but changes with codec and level. SHA-256 of the plaintext is codec independent but needs decompression to check. The two chain links tie the chunk into the project's history but do not prove the stored bytes.

**Manifest.** Columns beside `data` (searchable and constrainable in SQL) or a first line inside the segment (self-contained when the bytes travel alone, but then nothing is readable without decompressing).

**Format name.** One `codec` string naming the whole encoding (`jsonl+zlib-9`), or separate `format` and `codec` columns. One string matches the existing `LedgerSegment.codec` field and cannot express an impossible pair.

## Decision

1. **Names.** `codec` names the whole encoding: `jsonl+<codec>-<level>`. The benchmark's candidates are `jsonl+zlib-6`, `jsonl+zlib-9`, `jsonl+lzma-6`, `jsonl+lzma-9e`, `jsonl+bz2-9`, `jsonl+zstd-3`, `jsonl+zstd-19`, `jsonl+zstd-22` and `jsonl+lz4`.
2. **Selection rule.** Discard every candidate whose p95 restore latency for one segment exceeds `restore_budget_ms` (a declared key, 12.c; proposed default 250, a budget and not a measurement). Among the rest take the highest ratio. Candidates within 5 percent of the best ratio tie, and the tie goes to the standard-library one, then to the lower p95. Until the benchmark has run, the default is `jsonl+zlib-9`.
3. **Dependencies.** No new codec dependency before the floor reaches 3.14 unless the benchmark shows a candidate beating the best standard-library one by more than 25 percent in ratio within the budget, and the operator accepts it. The margin is a proposal.
4. **Chunk rule.** Fixed count aligned to seq (option i). `W` is a declared key, chosen by the benchmark from 256, 1024 and 4096; proposed default 1024 until measured. Only a whole window wholly outside the raw tier is sealed, so `TierConfig`'s counts round down to window boundaries.
5. **Content address.** `digest` stays SHA-256 of the stored bytes. The manifest adds `plaintext_digest`, `plaintext_bytes`, `prev_link`, `end_link`, `chain_scheme` and `event_digests` (the ordered `(seq, digest)` pairs, stored uncompressed).
6. **Migration.** The migration that creates `ledger_segment` (`0025` or the next free number when it is written) carries these columns. No segment row exists anywhere yet, so nothing is backfilled. The table is append-only like the ledger.
7. **Hash walk**, over one project's segments in `first_seq` order, with nothing decompressed:
   1. `sha256(data) == digest` for every segment.
   2. Each `first_seq` follows the previous `last_seq` with no gap and no overlap.
   3. Each `prev_link` equals the previous segment's `end_link`; with `first_seq == 1` it equals `LedgerChain.genesis(project_id)`.
   4. The manifest's `event_digests` covers exactly `first_seq..last_seq`.
   5. The first raw event, linked from the newest `end_link`, verifies against the raw tail.
   This proves the stored bytes and the order of the manifests. It does not prove that the bytes decompress to the records the links claim. The **deep verify** does: decompress, then `LedgerChain.verify(project_id, events, prev_link=prev_link, anchors={last_seq: end_link})`, and compare `plaintext_digest` and `event_digests`.
8. **R6 over a tiered range** folds the manifests' `event_digests` with the raw tail's digests in seq order, with nothing decompressed. A gate that must not trust the manifest runs the deep verify.

## Benchmark method

- **Inputs.** Full ledgers from this project's own deployments, exported as `LedgerLines` bytes, not the published shard, which withholds events. Each corpus is identified by its `digest_range` and event count. Corpora stay on the machine that holds them; results carry sizes and timings only, never event content (SD-01 §1, 7.c).
- **Matrix.** Every codec above, times `W` in 256, 1024 and 4096, plus the per-record encoding `TierManager` uses today as the baseline.
- **Metrics.** Ratio is plaintext bytes over stored bytes. Compress throughput is plaintext MiB per second. Restore latency is p50 and p95 per segment, and the total for a whole project. Write amplification is bytes written by tiering over bytes appended. Peak resident memory per run.
- **Machines.** Arch Linux and macOS (8.h), each recording CPU model, core count, Python and library versions.
- **Runs.** At least five per cell, warm and cold reported apart.
- **Output.** An append-only `docs/measurements/ledger-codec.jsonl`, written by `scripts/ledger_codec_benchmark.py`. Any table in the docs is generated from it.
- **In production** (8.g) each seal records plaintext bytes, stored bytes and duration in the ledger.

## Consequences

- Per-record compression is replaced by per-window segments, so the tier store port changes shape before a PostgreSQL adapter is written.
- Reading one old record decompresses one window.
- The manifest costs one `(seq, digest)` pair per record, uncompressed.
- A change of codec writes new segments under a new name; old segments keep their reader.

## Lanes this unblocks

| Slug-to-be | Title | Scope | Files |
|---|---|---|---|
| segment-manifest | Manifest fields on the segment | `LedgerSegment` and its interface gain the fields of decision 5 | `ledger_segment.py`, its test |
| segment-migration | `ledger_segment` table and ORM | Migration and repository behind the tier store port | migration, repository, interface, integration test |
| codec-classes | One class per chosen codec | Each behind `CompressionCodecInterface` | one source, one test each |
| hash-walk | Verify without decompressing | Decision 7 as a pure domain service | service, interface, test |
| benchmark | The benchmark script | The method above | script, test |
| corpus-export | Full-ledger corpus exporter | `LedgerLines` bytes plus `digest_range` | service, interface, test |

## Open decisions for the operator

From #114, quoted word for word and **not answered here**:

1. > **"Stored encrypted on github / forgejo so the search engine can work."** 7.a says
   > anyone must be able to search the ledger, "no privileged reader, no gated truth". Is the
   > intent (a) to encrypt only what 7.c already redacts (secrets, private details) while the
   > rest stays publicly searchable, (b) to keep an encrypted *backup* copy on the forge
   > separate from the public shard, or (c) something else? Search over an encrypted ledger
   > needs the key, which gates the truth.
3. > **Defaults for N and M.** Set by measurement (8.g) on this repository's ledgers, or
   > fixed by you?
4. > **Where does the archive live by default:** the blob surface (Garage, 8.b), the forge
   > (per the comment), or both?

Raised here: is the 25 percent margin of decision 3 the right price for a new codec dependency?

## Verification owed

- Every benchmark run. No candidate has been measured.
- External and unverified here: zstd's and lz4's speed and ratio, and dictionary training.
- The hash walk against a real sealed ledger.
- The command facts on Arch Linux; they were run on macOS only.
