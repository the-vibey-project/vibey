* **engine:** a failed gate keeps its whole output under `~/.local/state/vibey/gate-logs`, and
  the repair is given the path with pytest's failures instead of the tail of the output.
* **engine:** only the newest `gates.log_keep` failed-gate logs are kept (200 by default), and a
  log folder that is a symbolic link is not written to.
