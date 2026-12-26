# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import http.client
import json
import secrets
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from vibey.infrastructure.gh.models.model_too_slow import ModelTooSlow
from vibey.infrastructure.gh.models.review_refused import ReviewRefused
from vibey.infrastructure.gh.services.interfaces.context_sizer_interface import (
    ContextSizerInterface,
)
from vibey.infrastructure.gh.services.interfaces.request_deadline_interface import (
    RequestDeadlineInterface,
)
from vibey.infrastructure.gh.services.interfaces.request_log_interface import RequestLogInterface
from vibey.infrastructure.gh.services.interfaces.sized_chat_interface import SizedChatInterface
from vibey.infrastructure.gh.services.interfaces.slot_wait_interface import SlotWaitInterface
from vibey.infrastructure.gh.services.local_review import LocalReview
from vibey.infrastructure.gh.services.request_deadline import RequestDeadline
from vibey.infrastructure.gh.services.review_outcome import ReviewOutcome
from vibey.infrastructure.gh.services.review_timings import ReviewTimings


@dataclass(frozen=True)
class SizedChat(SizedChatInterface):
    """One `/api/chat` request sized, sent and read so a verdict is never about a partial prompt.

    #1090 surfaced as "Unterminated string": the model read its whole 31,765-token prompt
    and ran out of room to finish its answer in the 1,004 tokens a 32,768 window left
    (`done_reason=length`). `answer` reads `done_reason` first and says so.

    The investigation found a worse failure the same code allowed. Left to its defaults,
    Ollama does not refuse a prompt over `num_ctx`: its context shift cuts it to about half
    the window and the model answers about the part it kept. Reproduced on this host (Ollama
    0.34.2, gpt-oss:20b, `num_ctx` 32768): a 36,798-token request came back as 16,386 prompt
    tokens, no error. Three guards, each covering what the one before cannot:

    - `ask` sizes from everything sent and refuses what the estimate says will not fit.
      The estimate is optimistic for dense text (a lockfile, hex, base64, CJK, emoji).
    - `seal` sends `truncate: false` and `shift: false`, so Ollama 0.34 refuses an
      oversized prompt with HTTP 400 instead of cutting it; `ask` surfaces that refusal.
    - For a runner that ignores those fields, `seal` puts a random check code at the start
      of the system prompt and another at the end of the user prompt, and `answer` refuses
      a reply whose schema field does not echo both. On this host the cut prompt above
      echoed the first code and not the second. A cut that kept both ends and dropped only
      the middle would pass this last guard; the second is the one that stops it.

    `answer` also keeps the upper-bound check on `prompt_eval_count`: a count past what the
    request was sized for means the reasoning reserve was eaten into.
    """

    canary_field: str = LocalReview.CANARY_FIELD
    code_bytes: int = 8

    def seal(self, payload: Mapping[str, Any], head: str, tail: str) -> dict[str, Any]:
        system, user = (message["content"] for message in payload["messages"])
        schema: Mapping[str, Any] = payload["format"]
        properties = dict(schema.get("properties", {}))
        if self.canary_field in properties:
            raise ValueError(f"the schema already has a field named {self.canary_field!r}")
        return {
            **payload,
            "messages": [
                {
                    "role": "system",
                    "content": LocalReview.CANARY_HEAD.format(code=head, field=self.canary_field)
                    + system,
                },
                {"role": "user", "content": user + LocalReview.CANARY_TAIL.format(code=tail)},
            ],
            # First, so the model writes the codes before anything else; a plain string --
            # never a const or an enum, which constrained decoding would fill in unread.
            "format": {
                **schema,
                "properties": {self.canary_field: {"type": "string"}, **properties},
                "required": [self.canary_field, *schema.get("required", [])],
            },
            "options": dict(payload.get("options", {})),
            # Refuse an oversized prompt rather than cut it (Ollama 0.34+).
            "truncate": False,
            "shift": False,
        }

    def size(self, payload: Mapping[str, Any]) -> int:
        """Every character `ask` would send for `payload`, check codes of the length it
        writes included -- so a caller can size a request before it has one to send."""
        code = "0" * (2 * self.code_bytes)
        sealed = self.seal(payload, code, code)
        system, user = (message["content"] for message in sealed["messages"])
        return len(system) + len(user) + len(json.dumps(sealed["format"]))

    def ask(
        self,
        base_url: str,
        payload: dict[str, Any],
        *,
        sizer: ContextSizerInterface,
        timeout: int,
        what: str,
        shown_chars: int,
        deadline: RequestDeadlineInterface | None = None,
        slot: SlotWaitInterface | None = None,
        log: RequestLogInterface | None = None,
        opener: Callable[..., Any] | None = None,
    ) -> dict[str, Any]:
        from vibey.infrastructure.gh.services.transport_retry import TransportRetry

        head, tail = secrets.token_hex(self.code_bytes), secrets.token_hex(self.code_bytes)
        sealed = self.seal(payload, head, tail)
        system, user = (message["content"] for message in sealed["messages"])
        total = len(system) + len(user) + len(json.dumps(sealed["format"]))
        if not sizer.fits(total):
            instructions = sizer.tokens(total - shown_chars)
            raise ReviewRefused(
                f"the {what} (~{sizer.tokens(shown_chars)} tokens) exceeds the sovereign"
                f" model's window ({sizer.window} tokens) once its ~{instructions} tokens of"
                f" instructions and the {sizer.reserve}-token reasoning reserve are counted",
                code=ReviewOutcome.DIFF_EXCEEDS_WINDOW,
            )
        num_ctx = sizer.num_ctx(total)
        sealed["options"]["num_ctx"] = num_ctx
        if sizer.reserve > 0:
            # The reserve, enforced: the most the model may write. Without it nothing capped
            # the answer but the window, and a 46,222-token part sized beside an 8,192-token
            # reserve went on writing ~9,950 tokens until a timeout cut it off (PR #1312).
            # Past it the reply says `done_reason=length`, which `answer` names.
            sealed["options"]["num_predict"] = sizer.reserve
        prompt_tokens = sizer.tokens(total)
        seconds = timeout if deadline is None else deadline.seconds(prompt_tokens, sizer.reserve)
        if log is not None:
            # One attempt: the slot probe below, if any, and the request after it.
            log.attempt()
        # After sizing, so the model is asked to come free for the window this request needs.
        waited = (
            None
            if slot is None or slot.seconds <= 0
            else slot.wait(base_url, str(payload.get("model", "")), num_ctx)
        )
        request = urllib.request.Request(
            f"{base_url.rstrip('/')}/api/chat",
            data=json.dumps(sealed).encode(),
            headers={"Content-Type": "application/json"},
        )
        entry = (
            None
            if log is None
            else log.open(
                ReviewTimings.REQUEST,
                chars=total,
                prompt_tokens_estimated=prompt_tokens,
                num_ctx=num_ctx,
                num_predict=sealed["options"].get("num_predict"),
                slot_waited_seconds=None if waited is None else round(waited, 3),
                deadline_seconds=seconds,
                deadline=(deadline or RequestDeadline(floor_seconds=seconds)).basis(
                    prompt_tokens, sizer.reserve
                ),
            )
        )
        # How the request ended, for its entry: `reviewed` once its answer is read as a
        # verdict, else the code of whatever stopped it -- and `unknown` for anything that
        # escapes unnamed, such as the process being interrupted while it waits.
        code = ReviewOutcome.UNKNOWN
        body: Any = None
        try:
            try:
                with LocalReview._post(request, seconds, opener=opener) as response:
                    body = json.loads(response.read())
            except urllib.error.HTTPError as error:
                # Caught here, before anything reads it as a `URLError` (its base class): the
                # server answered, so it is not "unreachable". With truncation off, a prompt
                # over the window is exactly this -- a 400 saying so.
                raise ReviewRefused(
                    f"the model server refused the request (HTTP {error.code}): {self.said(error)}",
                    code=ReviewOutcome.MODEL_REFUSED,
                ) from error
            except LocalReview.TRANSPORT_ERRORS as error:
                # Without a slot wait nothing says the model was free when the clock started,
                # so a timeout may have been a queue: it stays a transport failure and is
                # retried.
                if waited is None or TransportRetry.code(error) != ReviewOutcome.MODEL_TIMEOUT:
                    raise
                how = (deadline or RequestDeadline(floor_seconds=seconds)).explain(
                    prompt_tokens, sizer.reserve
                )
                raise ModelTooSlow(
                    f"the model came free {waited:.0f}s after asking and then did not finish"
                    f" this request within its {seconds}s deadline ({how}): slow on this"
                    " input, not unreachable or busy, and at temperature 0 the same request"
                    " would run the same way again, so it is not retried"
                ) from error
            verdict = self.answer(body, num_ctx=num_ctx, reserve=sizer.reserve, codes=(head, tail))
            code = ReviewOutcome.REVIEWED
            return verdict
        except Exception as error:
            code = self.code(error)
            raise
        finally:
            if log is not None and entry is not None:
                log.close(entry, code=code, answered=body is not None, ollama=log.figures(body))

    @staticmethod
    def code(error: BaseException) -> str:
        """Why a request gave no verdict, in `vibey.infrastructure.gh.services.review_outcome`'s closed vocabulary:
        a refusal's own code, a transport failure's (`TransportRetry.code`), an answer that
        is not a verdict at all, or `unknown` -- never a new word."""
        from vibey.infrastructure.gh.services.transport_retry import TransportRetry

        if isinstance(error, ReviewRefused):
            return error.code
        if isinstance(error, LocalReview.TRANSPORT_ERRORS):
            return TransportRetry.code(error)
        if isinstance(error, KeyError | TypeError | AttributeError | json.JSONDecodeError):
            return ReviewOutcome.ANSWER_UNUSABLE
        return ReviewOutcome.UNKNOWN

    def said(self, error: urllib.error.HTTPError) -> str:
        """The server's own reason for refusing, unwrapped.

        Ollama nests its runner's JSON error inside a string --
        `{"error": "{\\"error\\": {\\"message\\": ...}}"}` -- so each layer is opened
        while it still parses, and the innermost message is what is said.
        """
        try:
            message = error.read().decode("utf-8", errors="replace").strip()
        except (OSError, http.client.HTTPException):
            # A body cut off mid-read (`IncompleteRead`) still leaves a clean refusal, in
            # the status line's words.
            message = ""
        for _ in range(3):
            try:
                parsed = json.loads(message)
            except ValueError:
                break
            inner = parsed.get("error", parsed.get("message")) if isinstance(parsed, dict) else None
            if isinstance(inner, dict):
                inner = inner.get("message")
            if not isinstance(inner, str):
                break
            message = inner.strip()
        return (message or str(error.reason) or "no reason given")[:500]

    def answer(
        self,
        body: Mapping[str, Any],
        *,
        num_ctx: int,
        reserve: int,
        codes: Sequence[str],
    ) -> dict[str, Any]:
        read = body.get("prompt_eval_count")
        if not isinstance(read, int):
            raise ReviewRefused(
                "the model did not report prompt_eval_count, so a truncated prompt cannot be"
                " ruled out",
                code=ReviewOutcome.PROMPT_TRUNCATED,
            )
        # The request was sized so the prompt fits in `num_ctx - reserve` by an estimate. A
        # model that read MORE than that has eaten into the room its reasoning and answer
        # needed, and the estimate was wrong by more than the reserve. This check can NOT see
        # a prompt Ollama cut to fit: that reads as about half the window (16,386 of 32,768
        # on this host), well under this bound. `seal`'s truncate/shift and check codes are
        # what catch a cut; this catches an estimate that let too much through.
        if read > num_ctx - reserve:
            raise ReviewRefused(
                f"the model read {read} prompt tokens of a {num_ctx}-token window, more than"
                f" the {num_ctx - reserve} this request was sized for beside its"
                f" {reserve}-token reasoning reserve: the prompt may have been truncated, so"
                " the model may not have seen all of it",
                code=ReviewOutcome.PROMPT_TRUNCATED,
            )
        message = body.get("message") or {}
        content = str(message.get("content") or "")
        thinking = str(message.get("thinking") or "")
        stopped = body.get("done_reason")
        if stopped == "length":
            raise ReviewRefused(
                f"the model ran out of room (done_reason=length, {len(thinking)} reasoning"
                f" chars, {len(content)} answer chars): it did not finish within its"
                f" {reserve}-token reasoning reserve, the most a request lets it write"
            )
        if stopped != "stop":
            raise ReviewRefused(
                f"the model stopped without finishing (done_reason={stopped!r},"
                f" {len(thinking)} reasoning chars, {len(content)} answer chars)"
            )
        if not content.strip():
            raise ReviewRefused(
                f"the model returned reasoning ({len(thinking)} chars) but no answer"
            )
        try:
            verdict = json.loads(content)
        except json.JSONDecodeError as error:
            raise ReviewRefused(
                f"the model's answer is not complete JSON ({len(content)} answer chars,"
                f" done_reason=stop): {error}"
            ) from error
        # Constrained decoding guarantees the schema, but this is the boundary with an
        # external process: assert the top-level shape rather than trusting it, so a gateway
        # that is not actually Ollama cannot hand back something that is not a verdict.
        if not isinstance(verdict, dict):
            raise TypeError(f"expected a JSON object, got {type(verdict).__name__}")
        # Taken out whatever it says: it is this request's evidence, not part of the verdict.
        echoed = verdict.pop(self.canary_field, None)
        if not codes or not isinstance(echoed, str) or any(code not in echoed for code in codes):
            raise ReviewRefused(
                "the model did not echo both of the request's check codes (it wrote"
                f" {str(echoed)[:80]!r}), so it may not have read the whole prompt: a prompt"
                " cut to fit the window loses the code at one end",
                code=ReviewOutcome.PROMPT_TRUNCATED,
            )
        return verdict
