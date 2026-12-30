* Waiting for another item to be integrated no longer overwrites a job's `last_error`, so a
  job that succeeded after waiting does not read as a fault. `queue.stuck` is warned once per
  entry, under the project whose work it is; later passes report one count instead of
  repeating every entry.
