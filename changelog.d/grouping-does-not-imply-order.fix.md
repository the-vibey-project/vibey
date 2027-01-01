* **engine:** grouping a BUILD plan into epics and phases no longer makes one group wait for
  the one before it. Items wait only for what they need, so independent features can run at
  once. A plan no larger than `[build.slicing] max_children` stays ungrouped even when the
  planner named epics, and the `plan_review` gate now shows the item count and longest chain.
