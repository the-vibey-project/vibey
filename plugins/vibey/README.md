# Vibey

Lets you drive vibey from your chat session. vibey is a free and open-source AI principal software engineer: a copilot for your Claude Code or Codex session.

**Use it when** you want to start projects, check progress or answer vibey's questions without leaving your chat.

```text
/plugin install vibey@vibey
```

The plugin needs the `vibey` program on your machine. This installs it:

```bash
uv tool install 'vibey-engine[hub]'
```

The plugin registers vibey's MCP server (`vibey mcp`), which gives your session tools to call. It also adds a skill that tells the session how to work with them. vibey needs more setup to run projects; see the [install guide](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/install.md).

## Skills

- **vibey-chat-driver**: how to drive vibey projects, human gates (points where vibey waits for your decision), workers, queues and budgets. It works from Claude Code, Codex, Claude Desktop, Cursor or VS Code over MCP.
