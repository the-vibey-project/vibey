* **engine:** a gate that fails after a merge is run once more before a repair is bought,
  and a pass is recorded as flaky. `[build] rerun_failed_gates = false` turns this off.
* **engine:** a failed gate's log holds at most `gates.log_max_bytes` (5 MB by default), keeping
  the end of the output.
