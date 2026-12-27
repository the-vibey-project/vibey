# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from enum import StrEnum


class Metric(StrEnum):
    """A quantity a reading gives (8.g)."""

    LATENCY_SECONDS = "latency_seconds"
    LATENCY_P50_SECONDS = "latency_p50_seconds"
    LATENCY_P95_SECONDS = "latency_p95_seconds"
    LATENCY_P99_SECONDS = "latency_p99_seconds"
    LATENCY_MAX_SECONDS = "latency_max_seconds"
    COUNT = "count"
    ERRORS = "errors"
    THROUGHPUT_PER_SECOND = "throughput_per_second"
    DEPTH = "depth"
    WAIT_SECONDS = "wait_seconds"
    OLDEST_AGE_SECONDS = "oldest_age_seconds"
    TURNS = "turns"
    INPUT_TOKENS = "input_tokens"
    OUTPUT_TOKENS = "output_tokens"
    TOKENS_PER_SECOND = "tokens_per_second"
    PROMPT_TOKENS_PER_SECOND = "prompt_tokens_per_second"
    LOAD_SECONDS = "load_seconds"
    MEMORY_BYTES = "memory_bytes"
    VRAM_BYTES = "vram_bytes"
    SIZE_BYTES = "size_bytes"
    CPU_LOAD_1M = "cpu_load_1m"
    COST_USD = "cost_usd"
