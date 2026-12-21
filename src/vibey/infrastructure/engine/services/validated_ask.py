# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A question to the local model whose answer must fit a JSON Schema -- checked here.

The sovereign producers ask in JSON mode, not with the schema compiled to a grammar:
the grammars compiled from their larger schemas stalled GPT-OSS on the reference host
(81e19457c, ba74746e2). JSON mode guarantees well-formed JSON and nothing about its
shape, and that is how `design.interview` failed eleven times running with
`KeyError: 'question_id'`: the prompt no longer carried the schema at all, so the model
chose its own key names, and the provider indexed the answer instead of checking it.

So the schema goes back into the prompt as text, the decoded answer is checked against
it, and a violation is re-asked ONCE with the violations named. A second failure is
`ModelAnswerRejected` -- an ENGINE-class failure saying what was wrong -- never a bare
`KeyError`. Bounded: one question costs at most two model calls here (and the chat
client's own length retry beneath each).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from typing import TypeVar, cast

from vibey.domain.engine.models.model_answer_rejected import ModelAnswerRejected
from vibey.infrastructure.engine.services.interfaces.json_shape_checker_interface import (
    JsonShapeCheckerInterface,
)
from vibey.infrastructure.engine.services.interfaces.ollama_chat_client_interface import (
    OllamaChatClientInterface,
)
from vibey.infrastructure.engine.services.interfaces.validated_ask_interface import (
    ValidatedAskInterface,
)
from vibey.infrastructure.engine.services.json_shape_checker import JsonShapeChecker

T = TypeVar("T")


class ValidatedAsk(ValidatedAskInterface):
    """One question in JSON mode, its answer checked, and one re-ask naming what failed."""

    SCHEMA_INSTRUCTION = (
        "Answer with exactly one JSON object that satisfies this JSON Schema, using its key "
        "names exactly and nothing else:\n"
    )

    REASK_INSTRUCTION = (
        "Your previous answer was rejected because it does not satisfy the JSON Schema:\n"
        "{violations}\n"
        "Answer again with one JSON object that satisfies the schema exactly."
    )

    @staticmethod
    def unwrap_encoded_objects(value: object, schema: Mapping[str, object]) -> object:
        """Where the schema wants an object and the model wrote a string that is that object's JSON,
        the object it meant.

        Measured live on gpt-oss in JSON mode: a work plan of two items came back with its second
        item as a string holding the whole item, encoded a second time with every quote escaped.
        The plan was otherwise sound, but the schema check named it (`$.items[1] must be of JSON
        type object, got string`) and the whole plan was regenerated for it. Nothing in the text is
        wrong: parsing the string gives exactly the object that was meant, so this reads it as one.
        It only ever replaces a string whose entire text parses as a JSON object, only where the
        schema says `object`, and only by that parse; any other string stays, and the check names
        it as before.
        """
        expected = schema.get("type")
        if expected == "object":
            if isinstance(value, str):
                decoded = ValidatedAsk._object_in(value)
                return (
                    value
                    if decoded is None
                    else ValidatedAsk.unwrap_encoded_objects(decoded, schema)
                )
            if isinstance(value, dict):
                properties = schema.get("properties")
                known = properties if isinstance(properties, Mapping) else {}
                return {
                    key: ValidatedAsk.unwrap_encoded_objects(child, known[key])
                    if isinstance(known.get(key), Mapping)
                    else child
                    for key, child in value.items()
                }
        if expected == "array" and isinstance(value, list):
            items = schema.get("items")
            if isinstance(items, Mapping):
                return [ValidatedAsk.unwrap_encoded_objects(child, items) for child in value]
        return value

    @staticmethod
    def _object_in(text: str) -> dict[str, object] | None:
        try:
            decoded = json.loads(text)
        except ValueError:
            return None
        return decoded if isinstance(decoded, dict) else None

    def __init__(
        self,
        chat: OllamaChatClientInterface,
        *,
        checker: JsonShapeCheckerInterface | None = None,
        reasks: int = 1,
    ) -> None:
        if reasks < 0:
            raise ValueError(f"reasks must not be negative, got {reasks}")
        self._chat = chat
        self._checker = checker if checker is not None else JsonShapeChecker()
        self._reasks = reasks

    async def ask(
        self,
        system: str,
        user: str,
        schema: Mapping[str, object],
        *,
        subject: str,
        decode: Callable[[dict[str, object]], T],
    ) -> T:
        instructed = (
            f"{system}\n\n{ValidatedAsk.SCHEMA_INSTRUCTION}{json.dumps(schema, sort_keys=True)}"
        )
        prompt = user
        violations: tuple[str, ...] = ()
        for _ in range(1 + self._reasks):
            # A string holding the object it should be is that object, encoded twice.
            answer = cast(
                dict[str, object],
                ValidatedAsk.unwrap_encoded_objects(
                    await self._chat.ask(instructed, prompt, "json"), schema
                ),
            )
            violations = self._checker.violations(answer, schema)
            if not violations:
                try:
                    return decode(answer)
                except (KeyError, TypeError, ValueError) as exc:
                    # What the schema cannot say -- a non-empty default, a criterion that
                    # exists, dependencies in order -- the caller's decoder does.
                    violations = (self._described(exc),)
            prompt = f"{user}\n\n" + ValidatedAsk.REASK_INSTRUCTION.format(
                violations="\n".join(f"- {violation}" for violation in violations)
            )
        raise ModelAnswerRejected(subject, violations)

    @staticmethod
    def _described(exc: Exception) -> str:
        if isinstance(exc, KeyError):
            return f"missing the key {exc.args[0]!r}"
        return str(exc)
