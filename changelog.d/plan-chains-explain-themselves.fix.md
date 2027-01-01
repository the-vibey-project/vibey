* **engine:** planners are no longer told to chain items that change the same file, which
  overrode the shared-file rule and made long serial plans. The plan review gate shows what
  each item waits for and why.
