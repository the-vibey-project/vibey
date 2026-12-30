* **engine:** build sessions stay inside their job. Planner sessions no longer make save points in
  your checkout (they committed uncommitted work and `.vibey/` files there); vibey's BUILD sessions
  refuse file edits outside their worktree; a tracked `AGENTS.md` or `CLAUDE.md` is left untouched;
  and commits carry the repository's provenance trailer. New `claudeloop run` options
  `--confine-writes` and `--no-save-points`.
