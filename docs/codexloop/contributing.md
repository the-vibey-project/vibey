# Contributing

codexloop is part of the one `vibey-engine` project, so it uses the repository's setup, tests and
gates. The full guide is [CONTRIBUTING.md](https://github.com/the-vibey-project/vibey/blob/develop/CONTRIBUTING.md).

## Setup

```bash
git clone https://github.com/the-vibey-project/vibey.git
cd vibey
uv run --extra dev vibey-gh setup
```

## Tests

```bash
uv run pytest tests/domain/codexloop tests/application/codexloop tests/infrastructure/codexloop tests/cli/codexloop --no-cov
uv run pytest -m system        # scripted system harness
uv run pytest -m live          # real Codex account (opt-in)
```

CI holds each enforced layer of the repository to 100% branch coverage.

## Commits

Conventional Commits (`feat:`, `fix:`, `test:`, `chore:`, `docs:`).

## Publishing

codexloop has no release of its own: it ships inside `vibey-engine`. [Publishing](publishing.md)
is kept as a record of the former standalone process.
