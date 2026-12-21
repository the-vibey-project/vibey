# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The forge adapter waits for a change request's checks to settle."""

from __future__ import annotations

import time
from typing import Any

from vibey.infrastructure.gh.services.forgejo_forge import ForgejoForge
from vibey.infrastructure.gh.services.gh_transport import GhTransport
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.git_lab_forge import GitLabForge

PULL = "repos/o/r/pulls/5"
SHA = "abcdef0123456789"
STATUS = f"repos/o/r/commits/{SHA}/status"
MR = "projects/o%2Fr/merge_requests/5"
HEAD = ({"head": {"sha": SHA}}, "")


class SequenceTransport:
    """Answers each route with its scripted answers in order, repeating the last one."""

    executable = "sequence"

    def __init__(self, routes: dict[str, list[tuple[Any, str]]]) -> None:
        self.routes = {key: list(answers) for key, answers in routes.items()}
        self.calls: list[tuple[str, ...]] = []

    def survey(self, args, *, cwd=None, stdin=None):
        del cwd, stdin
        self.calls.append(tuple(args))
        key = args[0] if len(args) == 1 else f"{args[0]} {args[1]}"
        answers = self.routes.get(key)
        if not answers:
            return [], f"no route for {key}"
        return answers.pop(0) if len(answers) > 1 else answers[0]


def _forgejo(tmp_path, routes):
    transport = SequenceTransport(routes)
    sleeps: list[float] = []
    forge = ForgejoForge(root=tmp_path, repository="o/r", transport=transport, sleep=sleeps.append)
    return forge, transport, sleeps


def _gitlab(tmp_path, routes):
    transport = SequenceTransport(routes)
    sleeps: list[float] = []
    forge = GitLabForge(root=tmp_path, repository="o/r", transport=transport, sleep=sleeps.append)
    return forge, transport, sleeps


def test_forgejo_wait_polls_the_combined_status_until_it_settles(tmp_path):
    pending = ({"state": "pending", "total_count": 2}, "")
    done = ({"state": "success", "total_count": 2}, "")
    forge, transport, sleeps = _forgejo(tmp_path, {PULL: [HEAD], STATUS: [pending, done]})
    assert forge.wait_for_checks(5, interval_seconds=30, timeout_seconds=90) == (True, "")
    assert sleeps == [30]
    assert transport.calls == [(PULL,), (STATUS,), (PULL,), (STATUS,)]
    for state in ("failure", "error"):
        answer = ({"state": state, "total_count": 1}, "")
        forge, _, sleeps = _forgejo(tmp_path, {PULL: [HEAD], STATUS: [answer]})
        expected = (False, f"checks on abcdef012345 ended {state}")
        assert forge.wait_for_checks(5, interval_seconds=30, timeout_seconds=90) == expected
        assert sleeps == []
    empty = ({"state": "", "total_count": 0}, "")
    forge, _, _ = _forgejo(tmp_path, {PULL: [HEAD], STATUS: [empty]})
    none_reported = (False, "no checks are reported on the change request's head")
    assert forge.wait_for_checks(5, interval_seconds=30, timeout_seconds=90) == none_reported


def test_forgejo_wait_times_out_without_sleeping_after_the_last_round(tmp_path):
    pending = ({"state": "pending", "total_count": 1}, "")
    forge, transport, sleeps = _forgejo(tmp_path, {PULL: [HEAD], STATUS: [pending]})
    timed_out = (False, "checks did not settle within 30 seconds")
    assert forge.wait_for_checks(5, interval_seconds=10, timeout_seconds=30) == timed_out
    assert sleeps == [10, 10]
    assert len(transport.calls) == 6
    forge, _, sleeps = _forgejo(tmp_path, {PULL: [HEAD], STATUS: [pending]})
    short = (False, "checks did not settle within 10 seconds")
    assert forge.wait_for_checks(5, interval_seconds=30, timeout_seconds=10) == short
    assert sleeps == []
    forge, _, _ = _forgejo(tmp_path, {PULL: [HEAD], STATUS: [([], "")]})
    assert forge.wait_for_checks(5, interval_seconds=10, timeout_seconds=10) == short


def test_forgejo_wait_reports_what_it_could_not_read(tmp_path):
    forge, _, _ = _forgejo(tmp_path, {})
    unrouted = (False, f"no route for {PULL}")
    assert forge.wait_for_checks(5, interval_seconds=30, timeout_seconds=60) == unrouted
    forge, _, _ = _forgejo(tmp_path, {PULL: [HEAD]})
    no_status = (False, f"no route for {STATUS}")
    assert forge.wait_for_checks(5, interval_seconds=30, timeout_seconds=60) == no_status
    forge, _, _ = _forgejo(tmp_path, {PULL: [({}, "")]})
    no_head = (False, "Forgejo did not answer the head of pull request 5")
    assert forge.wait_for_checks(5, interval_seconds=30, timeout_seconds=60) == no_head
    forge, transport, _ = _forgejo(tmp_path, {})
    refused = (False, "checks cannot be polled every 0 seconds")
    assert forge.wait_for_checks(5, interval_seconds=0, timeout_seconds=60) == refused
    assert transport.calls == []


def test_gitlab_wait_reads_the_head_pipeline(tmp_path):
    running = ({"head_pipeline": {"status": "running"}}, "")
    success = ({"head_pipeline": {"status": "success"}}, "")
    forge, _, sleeps = _gitlab(tmp_path, {MR: [running, success]})
    assert forge.wait_for_checks(5, interval_seconds=30, timeout_seconds=60) == (True, "")
    assert sleeps == [30]
    for status in ("failed", "canceled", "skipped"):
        answer = ({"head_pipeline": {"status": status}}, "")
        forge, _, _ = _gitlab(tmp_path, {MR: [answer]})
        ended = (False, f"the head pipeline ended {status}")
        assert forge.wait_for_checks(5, interval_seconds=30, timeout_seconds=60) == ended
    no_pipeline = (False, "no pipeline ran on the merge request's head")
    for answer in (({"head_pipeline": None}, ""), ([], "")):
        forge, _, _ = _gitlab(tmp_path, {MR: [answer]})
        assert forge.wait_for_checks(5, interval_seconds=30, timeout_seconds=60) == no_pipeline
    pending = ({"head_pipeline": {"status": "pending"}}, "")
    forge, _, sleeps = _gitlab(tmp_path, {MR: [pending]})
    timed_out = (False, "checks did not settle within 20 seconds")
    assert forge.wait_for_checks(5, interval_seconds=10, timeout_seconds=20) == timed_out
    assert sleeps == [10]
    forge, _, _ = _gitlab(tmp_path, {})
    unrouted = (False, f"no route for {MR}")
    assert forge.wait_for_checks(5, interval_seconds=30, timeout_seconds=60) == unrouted
    forge, transport, _ = _gitlab(tmp_path, {})
    refused = (False, "checks cannot be polled every -5 seconds")
    assert forge.wait_for_checks(5, interval_seconds=-5, timeout_seconds=60) == refused
    assert transport.calls == []


def test_github_waits_with_pr_checks_watch(fake_gh, tmp_path):
    fake_gh.script({"pr checks 5 --watch --interval 30": {"out": "all passing"}})
    forge = GitHubForge(root=tmp_path)
    assert forge.wait_for_checks(5, interval_seconds=30, timeout_seconds=600) == (True, "")
    argv = ["pr", "checks", "5", "--watch", "--interval", "30"]
    assert fake_gh.invocations() == [{"argv": argv, "cwd": str(tmp_path.resolve()), "stdin": None}]
    bound_key = "pr checks 5 --repo o/r --watch --interval 30"
    fake_gh.script({bound_key: {"out": "1 failing check", "code": 1}})
    bound = GitHubForge(root=tmp_path, repository="o/r")
    failed = (False, "1 failing check")
    assert bound.wait_for_checks(5, interval_seconds=30, timeout_seconds=600) == failed
    bound_argv = ["pr", "checks", "5", "--repo", "o/r", "--watch", "--interval", "30"]
    assert fake_gh.invocations()[-1]["argv"] == bound_argv
    fake_gh.script({bound_key: {"code": 8}})
    exited = (False, "`gh pr checks` exited 8")
    assert bound.wait_for_checks(5, interval_seconds=30, timeout_seconds=600) == exited
    absent = GhTransport(executable="gh-not-installed")
    missing = GitHubForge(root=tmp_path, transport=absent)
    not_installed = (False, "the GitHub CLI (`gh-not-installed`) is not installed")
    assert missing.wait_for_checks(5, interval_seconds=30, timeout_seconds=600) == not_installed


def test_forgejo_and_gitlab_compare_equal_whatever_they_sleep_with(tmp_path):
    assert ForgejoForge(root=tmp_path, sleep=[].append) == ForgejoForge(root=tmp_path)
    assert GitLabForge(root=tmp_path, sleep=[].append) == GitLabForge(root=tmp_path)
    assert "sleep" not in repr(ForgejoForge(root=tmp_path))
    assert "sleep" not in repr(GitLabForge(root=tmp_path))
    assert ForgejoForge(root=tmp_path).sleep is time.sleep
    assert GitLabForge(root=tmp_path).sleep is time.sleep
