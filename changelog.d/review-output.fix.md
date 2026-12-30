* REVIEW checks what BUILD built, not your checkout: its checks run in the integration
  worktree, and the default `ruff` check reads only the files the build changed, each in its
  runner's directory. `DEMO.md` names the gates of the work items covering each criterion, and
  `run-it.sh` runs your declared runners instead of a bare `pytest`.
