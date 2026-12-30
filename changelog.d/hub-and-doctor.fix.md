- `vibey mcp` no longer exits when the hub is slow to start: the call fails, and says why the
  hub stopped (for example pending migrations).
- `vibey hub start` notices at once when the hub it launched has exited.
- Plain `vibey doctor` reports pending migrations.
