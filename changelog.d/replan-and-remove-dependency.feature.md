* **cli:** at the `plan_review` gate you can send a plan back with
  `vibey answer GATE_ID --choice replan --notes '...'`, keeping the project, and
  `vibey plan remove-dependency PROJECT_ID ITEM DEPENDENCY` lets an item that has not started
  stop waiting for another. On a split-role database install, run the latter with the owner's
  URL.
