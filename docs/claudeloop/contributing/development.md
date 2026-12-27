# Development setup

claudeloop is part of the one `vibey-engine` project, so it uses the repository's setup, hooks,
branch flow and gates. The full guide is [CONTRIBUTING.md](https://github.com/the-vibey-project/vibey/blob/develop/CONTRIBUTING.md).

## Clone and install

```bash
git clone https://github.com/the-vibey-project/vibey.git
cd vibey
uv run --extra dev vibey-gh setup
```

Requires Python 3.12+ on macOS or Linux.

## The branch model (gitflow)

1. Branch from `develop`.
2. Commit using [Conventional Commits](https://www.conventionalcommits.org/); a hook rejects
   anything else.
3. Open a pull request into `develop`. The merge train squash-merges it once checks and approval
   are in.
4. `vibey-gh promote` carries `develop` to `main`, and a push to `main` publishes `vibey-engine`.

## Running the quality gates locally

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy --strict src/vibey
uv run lint-imports
uv run pytest tests/domain/claudeloop tests/application/claudeloop tests/cli/claudeloop --no-cov
```

See [testing.md](testing.md) for the test suite.

## Where new code belongs

See [`../architecture/overview.md`](../architecture/overview.md#where-new-code-belongs-a-quick-test)
for the decision test.
