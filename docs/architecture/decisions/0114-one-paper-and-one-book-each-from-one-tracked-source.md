# 0114 — One paper and one book, each from one tracked source

**Status:** proposed · **Date:** 2026-12-20 · **Issue:** [#155](https://github.com/the-vibey-project/vibey/issues/155) · **Amends:** ADR-0032 (its "Single sources" bullet) · **Cites:** doctrines 6 (the research paper) and 7 (the never-lost reader), sub-doctrines 10.f and 12.e, ADR-0021, ADR-0037, ADR-0078 · **Evidence:** `develop` at `e859d7e36`, read 2026-12-20

**Owes:** one operator decision, listed under *Open decision for the operator*. The record states what is true of the tree and what the guard enforces. It does not choose the fate of the two remaining tenant book definitions.

## Context

ADR-0032 named the single sources of the paper (`docs/paper.md`) and of the book (the `properdocs.yml` navigation). It was written for one paper per repository "plus companions", and it said nothing about the tenant papers and tenant book definitions that the absorbed repositories brought with them. Until PR #1856 the tree tracked six tenant papers and eight tenant book definitions beside the root ones. They were separate papers with their own theses, and several contradicted the canon (10.f): the qwenloop paper named Qwen 2.5 Coder as the default after 8.d designated GPT-OSS 20B.

Facts checked at the evidence cutoff:

- `git ls-files '*docs/paper.md'` prints only `docs/paper.md`. The `legacy_papers` list in `tests/meta/single_source.toml` is empty.
- `git ls-files '*properdocs.yml' '*mkdocs.yml'` prints three files: the root `properdocs.yml`, `src/vibey_runners/codex/properdocs.yml` and `src/vibey_tools/skills/mkdocs.yml`. The last two are the recorded exceptions.
- The two exceptions do not publish. The root `release-surfaces.yml` builds the book from `config=properdocs.yml` and the paper from `docs/paper.md`, and no step reads a tenant file. What reads them is the `docs` row of `.github/ci-matrices.toml`, which runs a strict build of each tenant's own site.
- Two guards hold the rule. `tests/meta/test_one_book_one_paper.py` pins the publishing wiring. `tests/meta/test_single_source_paper_and_book.py` pins the tracked-file set, against the exception list, which can only shrink.
- The root paper absorbed the tenant material. Its engine-family, exact-head, retrieval and bootstrap sections carry what the tenant papers argued, brought to the current canon.

## Decision

**Each channel publishes one paper and one book, and each has exactly one tracked publishing source.**

- **The paper** is `docs/paper.md`. No tenant tracks a `docs/paper.md`. A tenant's findings belong in the root paper, where the publishability gate (`scripts/paper_publishability.py`) and the figure pins already govern them.
- **The book** is the root `properdocs.yml` navigation. A tenant book definition may be tracked only as a recorded exception: a build check that publishes nothing, listed with its reason in `tests/meta/single_source.toml`. The list can only shrink, and an entry leaves in the same change that removes its file.
- **"Single" is per channel.** `main` and `develop` each publish their own paper and book, as ADR-0032's stable addresses already say.
- **A retired tenant paper stays in history.** Its last commit is the citation; nothing is republished from it.

ADR-0032 is amended by this record and is not edited in place: its "Single sources" bullet reads as this record says, and the rest of ADR-0032 stands.

## Open decision for the operator

The two recorded exceptions are the last tenant book definitions: `src/vibey_runners/codex/properdocs.yml` and `src/vibey_tools/skills/mkdocs.yml`. Each is exercised by a strict CI build. Three ways to end the debt, one line each:

1. **Remove both**, drop the two `docs` matrix rows and the two exception entries together, and fold anything worth reading into the root navigation.
2. **Fold them into the root nav**, so the one book carries tenant documentation, and re-run the meta tests that read the nav.
3. **Keep them as named non-publishing checks**, with the reason written beside each entry, and let the guard keep treating them as exceptions.

This record takes none of the three. Whether tenant documentation belongs in the one book is a content judgement.

## Consequences

- #155's acceptance criteria are met by what is already merged, plus this record. Its remaining half, a comprehensive paper over the whole development cycle, moved to #301 under the issue's own Scope item 6.
- Nothing here changes a workflow, a guard or a published artifact.
- The advertised ADR count in `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, `README.md` and `docs/index.md` is 114, and the record is in the book's navigation.
