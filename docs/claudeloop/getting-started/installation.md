# Installation

## Requirements

- Python 3.12 or newer (CI tests 3.12–3.14 on Ubuntu).
- **macOS or Linux only.** Windows is not a supported target: this project
  is developed and CI-tested on Unix, classifiers declare MacOS and POSIX
  Linux only, and optional TTS falls back to `say` / `espeak`. POSIX paths
  and permission-bypass operation are assumed throughout. Windows-only bug
  reports will be closed unless someone is volunteering to own a port.
- A way to authenticate with Claude: sign in to Claude Code. To bill an API key instead, set
  `ANTHROPIC_API_KEY` or `ANTHROPIC_AUTH_TOKEN` and pass `--allow-api-key` to `claudeloop run`;
  without that flag a run ignores both. The Claude CLI comes bundled with `claude-agent-sdk`, so a separate
  install is not needed. A local backend profile needs no Anthropic account.

## From PyPI

`claudeloop` is not a PyPI project of its own. It ships inside the `vibey-engine`
distribution, which installs every `*loop` runner and every family tool in one
step (vibey ADR-0037):

```bash
pipx install vibey-engine
```

[`pipx`](https://pipx.pypa.io) is recommended over a bare `pip install` for
CLI tools — it isolates the install into its own virtual environment so the
dependencies never collide with anything else on your system. A plain

```bash
pip install vibey-engine
```

works too, inside whatever virtual environment you're already using. Note that
the distribution and every bundled library require **Python 3.12 or newer**.

## From source (for development)

```bash
git clone https://github.com/the-vibey-project/vibey.git
cd vibey
uv run --extra dev vibey-gh setup
```

See [`../contributing/development.md`](../contributing/development.md) for
how to run the quality gates locally.

## Verifying the install

```bash
claudeloop --version
claudeloop --help
```

If `claudeloop` isn't on your `PATH` after a `pipx install vibey-engine`, run
`pipx ensurepath` and open a new shell.
