* **engine:** a DESIGN or DECOMPOSE reply that ends with the loop done marker is read instead of
  being thrown away as invalid JSON. One that cannot be read is kept as text, the model is told
  what was wrong once, and a second failure parks the job at a `model_reply_unreadable` gate
  rather than buying more attempts.
