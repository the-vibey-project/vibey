* **engine:** token counts and `tokens_per_second` in engine measurements are no longer
  redacted as credentials, so measured evidence is used again. Records already stored redacted
  still count for their outcome and latency, and an unreadable record is reported once.
