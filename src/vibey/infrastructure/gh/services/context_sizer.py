# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import TYPE_CHECKING

from vibey.infrastructure.gh.services.interfaces.context_sizer_interface import (
    ContextSizerInterface,
)

if TYPE_CHECKING:
    pass
from vibey.infrastructure.gh.services.fit_support import FitSupport


class ContextSizer(ContextSizerInterface):
    """A context window that actually fits the prompt — the one rule every local call uses.

    Ollama loads models with a small default context (4096 tokens here). Sending a
    60,000-character diff into that does not error: llama.cpp repeatedly shifts the
    window instead, and generation degrades from seconds to never-finishes — observed in
    production as the fallback timing out at 600s and then 1800s on a 717-line diff a
    10,000-character slice of which reviewed in 17 seconds. Code tokenizes at roughly
    3 characters per token. Capped because an enormous request should fail visibly rather
    than exhaust the host.

    A cap is also a promise the caller must keep. By default Ollama does not refuse a
    prompt larger than `num_ctx`: its context shift (`llm/llama_server.go`) cuts the prompt
    to about `num_ctx - (num_ctx - num_keep) / 2` tokens -- roughly HALF the window -- and
    the model answers about the part it kept, with no error. Reproduced on this host
    (Ollama 0.34.2, gpt-oss:20b, `num_ctx` 32768): a 36,798-token request came back with
    `prompt_eval_count` 16,386. A cut prompt therefore reads as about half the window, not
    as the whole of it, and no count of what was read can tell it from a short prompt.

    So this is only the first of three guards. The caller sizes from EVERYTHING it sends
    (system prompt, user prompt, schema), asks `fits` before sending, and trims or refuses
    with `room_chars` when the answer is no; `reserve` is room for the model's reasoning
    and its answer, not a rounding margin. But `tokens` is an estimate, and optimistic for
    dense text (a lockfile, hex, base64, CJK, emoji), so the request itself also switches
    truncation off and carries a canary -- see `vibey.infrastructure.gh.services.sized_chat.SizedChat`.

    Each of those numbers is a keyword with that value as its default (ADR-0018); the
    defaults reproduce the rule `local_review` shipped with exactly.
    """

    def __init__(
        self,
        *,
        floor_tokens: int = FitSupport.DEFAULT_CONTEXT_FLOOR_TOKENS,
        ceiling_tokens: int = FitSupport.DEFAULT_CONTEXT_CEILING_TOKENS,
        chars_per_token: int = FitSupport.DEFAULT_CHARS_PER_TOKEN,
        reserve_tokens: int = FitSupport.DEFAULT_CONTEXT_RESERVE_TOKENS,
    ) -> None:
        # `type(...) is int`, not `isinstance`: a bool is an int, and a float (nan among
        # them) is a configuration mistake the comparisons below would wave through.
        if (
            type(chars_per_token) is not int
            or not 1 <= chars_per_token <= FitSupport.MAX_CHARS_PER_TOKEN
        ):
            raise ValueError(
                f"chars_per_token must be a whole number from 1 to {FitSupport.MAX_CHARS_PER_TOKEN}"
            )
        if floor_tokens > ceiling_tokens:
            raise ValueError("floor_tokens must not exceed ceiling_tokens")
        if type(reserve_tokens) is not int or reserve_tokens < 0:
            raise ValueError("reserve_tokens must be a whole number, never negative")
        if reserve_tokens >= ceiling_tokens:
            raise ValueError("reserve_tokens must leave room for a prompt under ceiling_tokens")
        self._floor = floor_tokens
        self._ceiling = ceiling_tokens
        self._chars_per_token = chars_per_token
        self._reserve = reserve_tokens

    @property
    def window(self) -> int:
        return self._ceiling

    @property
    def reserve(self) -> int:
        return self._reserve

    def tokens(self, chars: int) -> int:
        return -(-chars // self._chars_per_token)

    def fits(self, prompt_chars: int) -> bool:
        return self.tokens(prompt_chars) + self._reserve <= self._ceiling

    def room_chars(self, prompt_chars: int) -> int:
        return max(0, (self._ceiling - self._reserve) * self._chars_per_token - prompt_chars)

    def num_ctx(self, prompt_chars: int) -> int:
        wanted = self.tokens(prompt_chars) + self._reserve
        return min(self._ceiling, max(self._floor, wanted))
