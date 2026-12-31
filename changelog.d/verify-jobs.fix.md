* **engine:** one `build.verify` per work item now judges it. A verify that was waiting on a
  repair no longer runs after the repair's own verify has passed and the worktree is gone, and
  none judges an item while its repair is still editing it. A gate whose working directory is
  missing says so, and no longer asks you to install the program.
