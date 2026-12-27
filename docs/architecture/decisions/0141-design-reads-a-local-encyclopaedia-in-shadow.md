# 0141 — DESIGN reads a local encyclopaedia, in shadow first

**Status:** proposed — needs operator ratification · **Date:** 2026-12-27 ·
**Cites:** proposed sub-doctrine 10.q; sub-doctrines 10.c, 10.e, 10.f, 10.o, 12.c · **Related:** ADR-0027, ADR-0031, ADR-0136 ·
**Issues:** [#226](https://github.com/the-vibey-project/vibey/issues/226), [#1607](https://github.com/the-vibey-project/vibey/issues/1607)

## Context

A DESIGN research step with no network has nothing to read unless the operator supplies it.
#226 asks for a local corpus. The operator chose both Wikipedia and Grokipedia, on the
condition that Grokipedia's terms allow copying.

- **Wikipedia.** Wikimedia publishes dumps for reuse. Its text is under CC BY-SA 4.0 (and GFDL),
  with attribution by link or URL to the page, share-alike for changes, and changes marked
  ([dumps legal](https://dumps.wikimedia.org/legal.html),
  [Terms of Use §7](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use), both read
  2026-12-27).
- **Grokipedia.** [xAI's terms](https://x.ai/legal/terms-of-service) answered an automated fetch
  with HTTP 403 on 2026-12-27, so they were not read. `grokipedia.com/robots.txt` disallows
  `/api/` and names no licence. Secondhand reports say xAI's terms bar scraping; they are not
  evidence either way. Copying is therefore not shown to be permitted.

## Decision

1. **One source now: Wikipedia.** Grokipedia is named in the catalogue with `copy_permitted`
   false. vibey has no downloader and no importer for it, and `vibey corpus build --source
   grokipedia` refuses. Only the operator changes that, after the terms have been read.
2. **vibey downloads nothing.** A person fetches a dump; `vibey corpus build` indexes the file.
   A declared, verified downloader is later work. `build` and `refresh` refuse, before writing,
   an index that would not fit on disk (#1609).
3. **The corpus is one SQLite FTS5 file** on the machine, built atomically from a MediaWiki XML
   export. It holds namespace-0 articles, not redirects, as plain text in passages. A dump that
   declares a DTD or entity, or does not come from a `wikipedia.org` site, is refused.
4. **Its own index, not vibey-skills'** (10.e): that engine indexes `SKILL.md` trees only and its
   packet has no article, revision or licence.
5. **Shadow first.** `[design.corpus] mode = "shadow"` makes `design.research` record a cited
   packet as a ledger artifact (`vibey_corpus_context_packet`) before it asks its provider. No
   DESIGN handler reads that event, so no prompt is built from it, and the job's outcome does not
   change. A corpus that cannot be read is recorded as `error` and fails nothing. `off` is the
   default. There is no `inject` mode yet.
6. **Every passage carries its provenance:** article and revision identifiers, revision date,
   permanent URL, licence and its URL, share-alike, and a one-line attribution that says the text
   was changed. The text is `UNTRUSTED` data (10.c).

7. **A refresh is a command.** `vibey corpus refresh` brings the index to a newer dump file,
   records `CorpusRefreshed` in the fleet ledger and measures itself (#1608, #1611); run again
   it does nothing. It is not a queued job and has no cadence: how current the corpus must be,
   and where it runs, are the operator's to decide (#226). One ledger shared by several
   machines holds one refresh history for them all.

## Consequences

Retrieval needs no network. Each attempt of a research job records its own packet. The index is
not published or redistributed by this project; a consumer that later quotes a passage into
anything published inherits attribution and share-alike.

Not built: a downloader, a queued or scheduled refresh, an `inject` mode, BUILD consumption,
and anything for Grokipedia. No real dump has been indexed, so no size, duration or latency
has been published. FTS5 build time and size at full English Wikipedia scale are unmeasured,
and the disk headroom is an estimate.

## Alternatives rejected

- **Kiwix ZIM files.** A prebuilt offline archive, but reading it needs a third-party library
  and its articles carry no revision identifier to cite.
- **An API mirror or live search.** Not offline.
- **Putting the packet in the prompt at once.** Its relevance has not been measured.
