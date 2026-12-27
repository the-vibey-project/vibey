# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ModelFamily:
    key: str
    label: str
    # The names (the part of a tag before `:`) this family covers. A name belongs when it is
    # one of these, or one of these followed by a digit or a hyphen (`llama3.1`, `starcoder2`,
    # `deepseek-coder-v2`): `codellama` is not `llama` and `codegemma` is not `gemma`.
    stems: tuple[str, ...]
    suggested_tag: str
