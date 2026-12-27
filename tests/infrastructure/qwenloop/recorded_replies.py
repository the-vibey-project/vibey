# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Replies recorded from a real model, pasted verbatim (#897, sub-doctrine 10.f).

Both were recorded on 2026-12-26 from `gpt-oss:20b` on a local Ollama, at its
OpenAI-compatible `/v1/chat/completions`, with `stream` false. The requests were the user
message "Reply with the single word: ready", and "Read the file README.md using the
read_file tool." with one `read_file(path)` function offered and `tool_choice` "auto".
"""

from typing import Any

OLLAMA_V1_GPT_OSS_ANSWER: dict[str, Any] = {
    "id": "chatcmpl-KH3VPJALRFVS2ZSFBLL5JGWNOV",
    "object": "chat.completion",
    "created": 1798329100,
    "model": "gpt-oss:20b",
    "system_fingerprint": "fp_ollama",
    "choices": [
        {
            "index": 0,
            "message": {
                "role": "assistant",
                "content": "ready",
                "reasoning": 'The user says: "Reply with the single word: ready". So we should respond with just "ready". Probably no punctuation? Single word. So answer: ready.',
            },
            "finish_reason": "stop",
        }
    ],
    "usage": {
        "prompt_tokens": 74,
        "prompt_tokens_details": {"cached_tokens": 0},
        "completion_tokens": 45,
        "total_tokens": 119,
    },
}

OLLAMA_V1_GPT_OSS_TOOL_CALL: dict[str, Any] = {
    "id": "chatcmpl-LFCVQQWWLJK2EYAZICNFVIOOQ7",
    "object": "chat.completion",
    "created": 1798329104,
    "model": "gpt-oss:20b",
    "system_fingerprint": "fp_ollama",
    "choices": [
        {
            "index": 0,
            "message": {
                "role": "assistant",
                "content": "",
                "reasoning": "We need to use the read_file tool to read README.md. The tool requires path. We'll call it.",
                "tool_calls": [
                    {
                        "id": "call_92v8s568",
                        "index": 0,
                        "type": "function",
                        "function": {"name": "read_file", "arguments": '{"path":"README.md"}'},
                    }
                ],
            },
            "finish_reason": "tool_calls",
        }
    ],
    "usage": {
        "prompt_tokens": 129,
        "prompt_tokens_details": {"cached_tokens": 0},
        "completion_tokens": 47,
        "total_tokens": 176,
    },
}
