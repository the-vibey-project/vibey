# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""AWS credentials come from the secrets store, and reach a child process alone (#493)."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

import pytest

from vibey.infrastructure.engine.models.aws_credentials_unavailable import (
    AwsCredentialsUnavailable,
)
from vibey.infrastructure.engine.models.command_result import CommandResult
from vibey.infrastructure.engine.services.aws_credential_source import AwsCredentialSource
from vibey.infrastructure.engine.services.aws_credentialed_executor import (
    AwsCredentialedExecutor,
)
from vibey.infrastructure.engine.services.in_memory_secrets import InMemorySecrets
from vibey.infrastructure.engine.services.interfaces.aws_credential_source_interface import (
    AwsCredentialSourceInterface,
)
from vibey.infrastructure.engine.services.interfaces.aws_credentialed_executor_interface import (
    AwsCredentialedExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.command_executor_interface import (
    CommandExecutorInterface,
)

ID, KEY, TOKEN = "aws/access_key_id", "aws/secret_access_key", "aws/session_token"
PRINT_ENVIRONMENT = (
    "import json, os; print(json.dumps({k: v for k, v in os.environ.items() "
    "if k.startswith('AWS_') or k == 'KEEP'}, sort_keys=True))"
)


async def _store(**values: str) -> InMemorySecrets:
    store = InMemorySecrets()
    names = {"id": ID, "key": KEY, "token": TOKEN}
    for name, value in values.items():
        await store.set_secret(names[name], value)
    return store


async def test_environment_reads_the_key_pair_and_session_token() -> None:
    source = AwsCredentialSource(await _store(id="i", key="k", token="t"))

    assert await source.environment() == {
        "AWS_ACCESS_KEY_ID": "i",
        "AWS_SECRET_ACCESS_KEY": "k",
        "AWS_SESSION_TOKEN": "t",
    }


async def test_a_missing_session_token_is_a_long_lived_pair() -> None:
    source = AwsCredentialSource(await _store(id="i", key="k"))

    assert set(await source.environment()) == {"AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"}


async def test_no_session_token_name_reads_none() -> None:
    source = AwsCredentialSource(
        await _store(id="i", key="k", token="t"), session_token_secret=None
    )

    assert set(await source.environment()) == {"AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"}
    assert source.secret_keys == (ID, KEY)


async def test_a_missing_key_names_the_key_never_a_value() -> None:
    source = AwsCredentialSource(await _store(key="k"))

    with pytest.raises(AwsCredentialsUnavailable) as raised:
        await source.environment()

    assert str(raised.value) == (
        "AWS credentials unavailable: secret 'aws/access_key_id' is not in the secrets store"
    )
    assert raised.value.__cause__ is None
    assert raised.value.__suppress_context__


async def test_secret_names_are_configurable() -> None:
    store = InMemorySecrets()
    await store.set_secret("prod/aws/id", "i")
    await store.set_secret("prod/aws/key", "k")

    source = AwsCredentialSource(
        store, access_key_id_secret="prod/aws/id", secret_access_key_secret="prod/aws/key"
    )

    assert await source.environment() == {"AWS_ACCESS_KEY_ID": "i", "AWS_SECRET_ACCESS_KEY": "k"}
    assert source.secret_keys == ("prod/aws/id", "prod/aws/key", TOKEN)


async def test_the_child_sees_only_the_declared_credentials() -> None:
    executor = AwsCredentialedExecutor(
        AwsCredentialSource(await _store(id="i", key="k")),
        environ={
            "AWS_PROFILE": "ambient",
            "AWS_ACCESS_KEY_ID": "AMBIENT",
            "PATH": os.environ["PATH"],
            "KEEP": "1",
        },
    )

    result = await executor.execute((sys.executable, "-c", PRINT_ENVIRONMENT))

    assert json.loads(result.stdout) == {
        "AWS_ACCESS_KEY_ID": "i",
        "AWS_SECRET_ACCESS_KEY": "k",
        "KEEP": "1",
    }


async def test_without_a_given_environment_the_process_environment_is_the_base() -> None:
    executor = AwsCredentialedExecutor(AwsCredentialSource(await _store(id="i", key="k")))

    result = await executor.execute((sys.executable, "-c", PRINT_ENVIRONMENT))

    seen = json.loads(result.stdout)
    assert {k: v for k, v in seen.items() if k.startswith("AWS_")} == {
        "AWS_ACCESS_KEY_ID": "i",
        "AWS_SECRET_ACCESS_KEY": "k",
    }


async def test_exit_code_and_streams_are_returned() -> None:
    executor = AwsCredentialedExecutor(AwsCredentialSource(await _store(id="i", key="k")))

    result = await executor.execute(
        (sys.executable, "-c", "import sys; print('o'); print('e', file=sys.stderr); sys.exit(3)")
    )

    assert result == CommandResult(3, "o\n", "e\n")


async def test_unavailable_credentials_start_no_process(tmp_path: Path) -> None:
    marker = tmp_path / "started"
    executor = AwsCredentialedExecutor(AwsCredentialSource(InMemorySecrets()))

    with pytest.raises(AwsCredentialsUnavailable):
        await executor.execute((sys.executable, "-c", f"open({str(marker)!r}, 'w').close()"))

    assert not marker.exists()


async def test_a_cancelled_call_takes_its_child_with_it(tmp_path: Path) -> None:
    started = tmp_path / "pid"
    executor = AwsCredentialedExecutor(AwsCredentialSource(await _store(id="i", key="k")))
    # More than the pipe and the stream buffer hold, so the pid is written only once
    # `execute` is reading. A cancel before that is asyncio's to clean up, not the executor's.
    script = (
        "import os, pathlib, sys, time; "
        "sys.stdout.write('x' * 2**20); sys.stdout.flush(); "
        f"pathlib.Path({str(started)!r}).write_text(str(os.getpid())); time.sleep(60)"
    )
    call = asyncio.create_task(executor.execute((sys.executable, "-c", script)))
    async with asyncio.timeout(30):
        while not (started.exists() and started.read_text()):
            await asyncio.sleep(0.01)

    call.cancel()

    with pytest.raises(asyncio.CancelledError):
        await call
    with pytest.raises(ProcessLookupError):
        os.kill(int(started.read_text()), 0)


def test_the_classes_satisfy_their_interfaces() -> None:
    source = AwsCredentialSource(InMemorySecrets())
    executor = AwsCredentialedExecutor(source)

    assert isinstance(source, AwsCredentialSourceInterface)
    assert isinstance(executor, AwsCredentialedExecutorInterface)
    assert isinstance(executor, CommandExecutorInterface)
