# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any

from vibey.infrastructure.gh.services.interfaces.answer_shape_interface import AnswerShapeInterface


class AnswerShape(AnswerShapeInterface):
    """How two answers to the same turn are compared (8.j: fidelity in the same breath).

    `structure` is what an agent loop acts on -- which tools were called, in order, with
    which argument names -- or, for a plain-text answer, that it was text. `exact` is the
    whole answer, content and arguments, hashed. How often one slot agrees with itself, run
    twice, is the baseline every other concurrency is held to.
    """

    @staticmethod
    def of(message: Mapping[str, Any]) -> tuple[str, str]:
        calls = []
        for call in message.get("tool_calls") or []:
            function = call.get("function", {}) if isinstance(call, dict) else {}
            arguments = function.get("arguments", {})
            name = str(function.get("name", ""))
            calls.append((name, arguments if isinstance(arguments, dict) else {}))
        content = str(message.get("content", "") or "")
        if calls:
            structure = "tools:" + ";".join(
                f"{name}({','.join(sorted(args))})" for name, args in calls
            )
        else:
            structure = "text:fenced" if "```" in content else "text"
        exact = hashlib.sha256(
            json.dumps({"content": content, "calls": calls}, sort_keys=True).encode()
        ).hexdigest()[:16]
        return structure, exact
