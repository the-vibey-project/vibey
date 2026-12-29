- A BUILD run's work is now committed on the item's branch however the run ends, so a retry
  no longer wipes what a local engine wrote.
- A run that reports completion with no change against its base, or without a file its
  verification names and the item was to write, now fails and follows the retry ladder.
- `build.verify` reviews the branch's diff against its base (it was `git diff HEAD`, which
  misses committed and new files) and names changed files the item did not declare.
- vibey's generated block in `CLAUDE.md`, `AGENTS.md` and the other router files no longer
  reaches the branch.
- A worktree with uncommitted files is kept after integration instead of being deleted; the
  job result says why.
