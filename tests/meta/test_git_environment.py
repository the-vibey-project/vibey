# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`InheritedGitEnvironment` removes git's variables and nothing that only looks like one."""

from tests.support.git_environment import InheritedGitEnvironment


def test_only_git_variables_are_removed() -> None:
    environment = {
        "GIT_DIR": "/repo/.git",
        "GIT_CONFIG_PARAMETERS": "'user.name'='x'",
        "GITHUB_ACTIONS": "true",
        "PATH": "/usr/bin",
    }

    removed = InheritedGitEnvironment(environment).remove()

    assert removed == ("GIT_CONFIG_PARAMETERS", "GIT_DIR")
    assert environment == {"GITHUB_ACTIONS": "true", "PATH": "/usr/bin"}
