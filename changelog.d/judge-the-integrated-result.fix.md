* **engine:** a work item's merge that fails its checks is taken back off the integration
  branch, so later items are no longer blamed for it; a check that was already failing without
  the item is said so and repaired once. New `gates.reconcile` commands repair what only the
  merged result can get wrong, such as two migration heads.
