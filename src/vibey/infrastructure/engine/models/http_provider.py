# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re


class HttpProvider:
    """A media provider that speaks the vibey media protocol over HTTP.

    The same class is the self-hosted default's real adapter (a model server on the operator's
    own hardware, ``external = false``) and the relay to a hosted provider (``external = true``,
    ``declared_paid`` when it costs anything). The protocol is vibey's, version 1:

        GET  {base}/v1/health                          -> 200 when the server can take work
        POST {base}/v1/generate                        -> {"operation_id", "state"}
             headers: Idempotency-Key; body: modality, prompt, output_format, reference_digests
        GET  {base}/v1/operations/{id}                 -> {"state", "detail", "output_format"}
        GET  {base}/v1/operations/{id}/artifact        -> the file's bytes

    State is one of ``pending``, ``running``, ``succeeded``, ``failed``. A server that speaks a
    different dialect is fronted by a small translator; nothing in vibey couples to a platform's
    native API. The bearer token is read from the environment variable the declaration names
    when a request is made and goes nowhere but the ``Authorization`` header: it is not stored,
    logged or put in an error. Redirects are never followed, so the token cannot be sent to a
    host the operator did not declare.
    """

    _OPERATION_ID = re.compile(r"[A-Za-z0-9._-]{1,128}")

    DEFAULT_TIMEOUT_SECONDS = 30.0
