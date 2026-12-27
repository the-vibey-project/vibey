# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`until` waits on work that runs in a thread, not only on the event loop."""

import asyncio
import time

import pytest

from tests.application.acp.acp_fakes import until


async def test_until_waits_for_work_in_a_thread() -> None:
    work = asyncio.create_task(asyncio.to_thread(time.sleep, 0.2))

    await until(work.done)

    assert work.done()


async def test_until_gives_up_loudly() -> None:
    with pytest.raises(AssertionError, match="never became true"):
        await until(lambda: False, within=0.05)
