# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The docker command line, one call at a time: `(exit code, stdout, stderr)`."""

import asyncio


class DockerCli:
    """Runs one docker command and waits for it. The `DockerRunner` the container classes take."""

    async def __call__(self, argv: list[str]) -> tuple[int, str, str]:
        process = await asyncio.create_subprocess_exec(
            *argv, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        out, err = await process.communicate()
        return (
            process.returncode if process.returncode is not None else 1,
            out.decode(errors="replace"),
            err.decode(errors="replace"),
        )
