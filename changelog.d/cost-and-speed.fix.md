* A job that fails the same way three times parks at once instead of using up its attempts,
  and a retried build item is told why it came back. The build review is told which checks
  already passed, to start no background commands, and its scratch files are removed. The
  planner is asked to chain items only when one needs another, so `vibey worker -j` has
  independent items to run.
