* **engine:** a `done` project no longer holds its checkout, so `vibey new` works there without
  `vibey abandon`. Reopening it for deployment is refused while another project holds the
  checkout. Needs `vibey migrate` (0030).
