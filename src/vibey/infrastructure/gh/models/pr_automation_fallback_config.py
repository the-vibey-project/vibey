# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PrAutomationFallbackConfig:
    """A local model that reviews when the paid path returns no verdict at all.

    An exhausted API key fails the review job before the model ever runs, and because the
    gate is a required check that turns a billing problem into a hard stop on every pull
    request. This runs a local model on a self-hosted runner in that case only — never in
    place of a review that actually ran and returned findings.

    ON by default, per sub-doctrine 8.a: the sovereign path is the PREFERENCE, so it may not
    be the one that has to be opted into while the paid lane runs automatically. That is safe
    without a self-hosted runner because the HEARTBEAT gates scheduling, not this flag — a
    repository with no fresh `heartbeat_ref` simply never offers the lane, so a default of
    true costs an adopter nothing until they stand a runner up deliberately.

    The runner still deserves care once it exists: GitHub says self-hosted runners should
    "almost never be used for public repositories" because any user can open a pull request
    against them. `trusted_only` keeps fork pull requests away from it entirely, and leaving
    that true is what makes the configuration defensible on a public repository.
    """

    enabled: bool = True
    runner_label: str = "vibey-local"
    # Where the sovereign lane runs. Empty: a self-hosted runner carrying `runner_label`,
    # its readiness read from the heartbeat. A GitHub-hosted runner label (e.g.
    # "ubuntu-24.04-arm"): the job pulls `model` onto that runner and is always ready,
    # because a hosted runner cannot be offline (the operator's decision, 2026-10-03:
    # every CI job on GitHub-hosted runners). Slower than a local accelerator, so the
    # deadline rates below must describe the hosted CPU, not the operator's machine.
    runs_on: str = ""
    model: str = "gpt-oss:20b"
    base_url: str = "http://127.0.0.1:11434"
    trusted_only: bool = True
    max_diff_chars: int = 60000
    # The most characters of `context_paths` documents a WHOLE review is shown, whatever
    # the window would allow. Its own key, never `max_diff_chars`: tied to the diff's
    # 60,000, this repository's two pages already took 59,607 of it, and a few hundred more
    # characters of README cut a page and turned every gate red. 120,000 is about twice what
    # those two pages hold today; the window, not this, is what usually binds.
    max_document_chars: int = 120000
    timeout_seconds: int = 600
    # The whole sovereign review job's wall-clock cap, in minutes: the rendered
    # `timeout-minutes` of `review-sovereign`. The paid review is declared `needs:` that job,
    # so this is also the most a slow lane can delay the paid verdict. 325 is what the
    # template carried before it was a key; a job that hits the cap yields no verdict and
    # the fallback decides, never a pass.
    job_timeout_minutes: int = 325
    heartbeat_ref: str = "refs/vibey-gh/sovereign-heartbeat"
    heartbeat_max_age_minutes: int = 15
    # How the review and triage reach the model (8.c): `auto` goes through sovereignloop
    # when `VIBEY_BUS_AMQP_URL` is set and the loop can answer, else direct to Ollama;
    # `loop` demands the loop and refuses without it; `direct` never uses it. The verdict
    # names the route taken.
    route: str = "auto"
    loop_command: tuple[str, ...] = ("vibey", "loop", "ask")
    # The documents the sovereign lane judges the documentation contract against when it
    # answers the WHOLE review because no paid review is declared (8.b). Fetched read-only
    # from the exact head through the contents API -- never a checkout -- and handed to the
    # model beside the diff, so the opening and onboarding judgments are made on the pages
    # they are about. A path absent at that head is skipped and the verdict says which
    # documents it saw.
    context_paths: tuple[str, ...] = ("README.md", "docs/index.md")
    # The model's window, as this host measured it -- never a number compiled into the
    # sizer. A request is sized from everything it sends and refused, or its optional
    # documents trimmed, rather than sent over this: left to its defaults Ollama does not
    # refuse an oversized prompt, it cuts it to about half the window and answers about
    # the rest. 65536 is what docs/plans/qwenstorm-3.0.0/bench/host-tuning.toml chose for
    # gpt-oss:20b. Kept equal to `vibey.infrastructure.gh.fit`'s defaults by a test.
    context_window: int = 65536
    # Room kept free for the model's reasoning AND its answer. #1090's whole review read its
    # whole 31,765-token prompt and then ran out of room to answer in the 1,004 tokens a
    # 32,768 window left it; re-run with room, it spent 3,676 tokens on both at default
    # reasoning (471 with `think = "low"`). Sent as the request's `num_predict`, so the room
    # promised is the room taken: before, nothing capped the answer, and PR #1312's first part
    # reasoned ~9,950 tokens past an 8,192 reserve until a fixed timeout cut it off, twice.
    # Measured on the operator's host's Ollama log (2026-09-30/10-01, gpt-oss:20b reviews):
    # answers finished at up to 11,832 tokens and cut-off ones had reached 15,578, so the
    # default is 16,384 -- and one that needs more is refused as `done_reason=length`, named.
    reasoning_reserve_tokens: int = 16384
    # Characters per token when estimating a prompt: pessimistic for prose and code
    # (measured: 3.95), optimistic for dense text such as a lockfile (about 2.1). The
    # estimate only decides what to trim; truncation is refused by the request itself.
    chars_per_token: int = 3
    # Ollama's `think` for a reasoning model: "low", "medium" or "high", or empty to send
    # nothing and keep the model's default. Empty by default: on #1090 "low" returned the
    # same verdict in an eighth of the tokens, but one sample is not a fidelity study.
    think: str = ""
    # The most parts a diff too large for one request is reviewed in. #1238's diff (~57,195
    # tokens) did not fit a 65,536-token window beside its instructions and the reasoning
    # reserve, and every pull request that large went to a human. Split by file and then by
    # hunk, each part is its own request held to the same guards, and a pass needs every
    # part to pass. Past this many parts the lane refuses and a human is asked, with the
    # reason; 1 never splits. Bounds the time a review may take: at most this many requests,
    # each up to its deadline (below) after up to `slot_wait_seconds` for the slot, each
    # retried as below.
    max_chunks: int = 6
    # Whether a hunk that only adds lines -- a new file's `@@ -0,0 +1,N @@`, or an insertion
    # -- and is too large for one part is split between lines into labelled pieces, each a
    # part held to every guard above, rather than refused. The 3.1.0 promotion gave no
    # verdict because a new 136,308-character file was one hunk, so any pull request adding
    # a large file went to a human. A hunk with context or removed lines is never split, and
    # one line too long for a part alone is still refused. false restores the refusal.
    split_added_hunks: bool = True
    # Further attempts after the model could not be reached, or was serving other work past
    # `slot_wait_seconds` -- never after a refusal or an answer that could not be read, and
    # never after a request that started on a free slot and then ran past its deadline: at
    # temperature 0 the same request reads and reasons the same way again (PR #1312's two
    # attempts generated 9,943 and 10,017 tokens before the same cut-off). #1241 went to a
    # human on one "timed out". 0 never retries.
    retries: int = 1
    # The wait before the first retry, doubled before each one after it.
    retry_backoff_seconds: int = 30
    # A request's deadline, scaled with what it sends and what it may generate rather than
    # one fixed number: `prompt tokens / prompt_tokens_per_second + reasoning_reserve_tokens /
    # output_tokens_per_second`, never under `timeout_seconds`. Measured 2026-10-01 on the
    # operator's host (Apple M5, 24 GB, gpt-oss:20b, Ollama's llama-server log): a
    # 46,222-token prompt took 145s to read (319 tokens/s) and a 57,227-token one 241s (237/s)
    # -- the rate falls as the prompt grows -- and answers came at 22.3-22.6 tokens/s. A
    # fixed 600s could not hold PR #1312's first part: 145s to read, then 455s of reasoning,
    # cut off unfinished. Both rounded down from what was measured; re-measure on another
    # host. 0 for both keeps the fixed `timeout_seconds`.
    prompt_tokens_per_second: int = 200
    output_tokens_per_second: int = 20
    # How long a request may wait for the model to come free before it is sent: a one-token
    # request at the same window goes first, and the review is sent only once it answers, so
    # a review queued behind another client's request is told apart from one the model is
    # slow on. The host's model serves one request at a time (its log: `n_slots = 1`), and on
    # 2026-09-30 a review sat ~10 minutes behind another client's and was then cut off 13
    # seconds into its own work, reported as a timeout. Past this wait the request is coded
    # `model_busy` and retried as above. 900 is the longest request any client of that host
    # was seen to hold the model (15m0s). 0 sends at once, without waiting.
    slot_wait_seconds: int = 900
    # Whether the review is also handed the full text, at the exact head, of the files the
    # diff changes -- as REFERENCE ONLY, never as something to judge. Measured 2026-10-01:
    # every one of five "blocking" findings checked was a false positive about unchanged
    # code just outside the diff ("ProcessReaper is not imported" -- it is, at lines 51-56
    # of that file), because the model saw the diff and nothing around it. Off by default,
    # so an adopter's review is unchanged until it declares this.
    source_context: bool = False
    # The most characters of those files one request is shown, whatever the window would
    # allow. Sources take only what is left after the diff and the declared documents --
    # the smallest kept whole, the rest sharing what is left, each cut to its head and the
    # lines around its changes -- and a source cut or left out is named in
    # the prompt but never makes a verdict partial -- they are reference, not the contract.
    max_source_chars: int = 60000
    # The most changed files fetched, and the largest one, in bytes, that is kept. A
    # sweep's hundreds of files, or a generated file, is not worth a runner's bandwidth.
    max_source_files: int = 30
    max_source_file_bytes: int = 1000000
    # Changed files never fetched as sources, as shell glob patterns matched against the
    # path and against its last component: lockfiles, minified and generated text, and
    # the binary formats a review can never read. A binary file that slips past is still
    # dropped, by its NUL bytes.
    source_exclude: tuple[str, ...] = (
        "*.lock",
        "*-lock.json",
        "*-lock.yaml",
        "go.sum",
        "*.min.js",
        "*.min.css",
        "*.map",
        "*.svg",
        "*.png",
        "*.jpg",
        "*.jpeg",
        "*.gif",
        "*.ico",
        "*.pdf",
        "*.woff",
        "*.woff2",
        "*.ttf",
        "*.zip",
        "*.gz",
    )

    def __post_init__(self) -> None:
        from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

        if not isinstance(self.runs_on, str) or (
            self.runs_on and not InfrastructureGhConfig._RUNNER_LABEL_RE.fullmatch(self.runs_on)
        ):
            raise ValueError(
                "pr_automation.fallback.runs_on must be empty (self-hosted) or one GitHub-hosted"
                f" runner label: {self.runs_on!r}"
            )
        InfrastructureGhConfig._unique_nonempty(
            "pr_automation.fallback.source_exclude", self.source_exclude
        )
        for pattern in self.source_exclude:
            # Word-split and used as a `case` pattern in the workflow's shell, so held to
            # the characters a path glob needs and nothing a shell or YAML would read.
            if not InfrastructureGhConfig._SOURCE_PATTERN_RE.fullmatch(pattern):
                raise ValueError(
                    "pr_automation.fallback.source_exclude entries must be plain glob"
                    f" patterns (letters, digits and . _ - / * ? [ ]): {pattern!r}"
                )
        InfrastructureGhConfig._unique_nonempty(
            "pr_automation.fallback.context_paths", self.context_paths
        )
        for entry in self.context_paths:
            # Word-split in the workflow's shell loop and spliced into a contents-API URL,
            # so the shape is held tight: repository-relative, never climbing, no glob, no
            # whitespace, no query.
            if (
                entry.startswith(("/", "~"))
                or ".." in Path(entry).parts
                or any(char.isspace() or char in "*?[]#&=" for char in entry)
            ):
                raise ValueError(
                    "pr_automation.fallback.context_paths entries must be plain"
                    f" repository-relative paths: {entry!r}"
                )
        if not self.enabled:
            return
        for name, value in (
            ("runner_label", self.runner_label),
            ("model", self.model),
            ("base_url", self.base_url),
        ):
            if not value.strip():
                raise ValueError(f"pr_automation.fallback.{name} must not be empty")
        if self.max_diff_chars < 1000:
            raise ValueError("pr_automation.fallback.max_diff_chars must be at least 1000")
        if type(self.max_document_chars) is not int or self.max_document_chars < 1000:
            raise ValueError(
                "pr_automation.fallback.max_document_chars must be a whole number, at least 1000"
            )
        if not 30 <= self.timeout_seconds <= 3600:
            raise ValueError("pr_automation.fallback.timeout_seconds must be between 30 and 3600")
        if type(self.job_timeout_minutes) is not int or not 10 <= self.job_timeout_minutes <= 350:
            raise ValueError(
                "pr_automation.fallback.job_timeout_minutes must be a whole number from 10 to 350"
            )
        if not self.heartbeat_ref.startswith("refs/"):
            raise ValueError("pr_automation.fallback.heartbeat_ref must be a full refs/ path")
        if self.heartbeat_ref.startswith("refs/heads/"):
            raise ValueError(
                "pr_automation.fallback.heartbeat_ref must not be a branch — a heartbeat"
                " under refs/heads/ becomes a branch every tidy pass has to reason about"
            )
        if self.heartbeat_ref.startswith("refs/tags/"):
            raise ValueError(
                "pr_automation.fallback.heartbeat_ref must not be a tag — every clone fetches"
                " tags, a release is cut from them, and the pre-push gate judges every tag in"
                " full, so a heartbeat there could never be published through it"
            )
        if self.route not in ("auto", "loop", "direct"):
            raise ValueError("pr_automation.fallback.route must be auto, loop or direct")
        if not self.loop_command or any(
            not isinstance(item, str) or not item.strip() for item in self.loop_command
        ):
            raise ValueError("pr_automation.fallback.loop_command must name a program")
        if not 1 <= self.heartbeat_max_age_minutes <= 1440:
            raise ValueError(
                "pr_automation.fallback.heartbeat_max_age_minutes must be between 1 and 1440"
            )
        if not 4096 <= self.context_window <= 1_048_576:
            raise ValueError(
                "pr_automation.fallback.context_window must be between 4096 and 1048576"
            )
        if not 1024 <= self.reasoning_reserve_tokens < self.context_window // 2:
            raise ValueError(
                "pr_automation.fallback.reasoning_reserve_tokens must be at least 1024 and"
                " under half of context_window, so a prompt still fits beside it"
            )
        # A whole number from 1 to 8 (`vibey.infrastructure.gh.fit.MAX_CHARS_PER_TOKEN`, kept equal by a
        # test). `type(...) is int`: TOML hands a float or a bool through unchanged, and a
        # nan compares false against both bounds.
        if type(self.chars_per_token) is not int or not 1 <= self.chars_per_token <= 8:
            raise ValueError(
                "pr_automation.fallback.chars_per_token must be a whole number from 1 to 8"
            )
        if self.think not in ("", "low", "medium", "high"):
            raise ValueError(
                f"pr_automation.fallback.think must be empty, low, medium or high: {self.think!r}"
            )
        # `type(...) is int` throughout: TOML hands a float or a bool through unchanged.
        if type(self.max_chunks) is not int or not 1 <= self.max_chunks <= 64:
            raise ValueError(
                "pr_automation.fallback.max_chunks must be a whole number from 1 to 64"
            )
        if type(self.split_added_hunks) is not bool:
            raise ValueError("pr_automation.fallback.split_added_hunks must be true or false")
        if type(self.retries) is not int or not 0 <= self.retries <= 5:
            raise ValueError("pr_automation.fallback.retries must be a whole number from 0 to 5")
        if (
            type(self.retry_backoff_seconds) is not int
            or not 0 <= self.retry_backoff_seconds <= 600
        ):
            raise ValueError(
                "pr_automation.fallback.retry_backoff_seconds must be a whole number from 0 to 600"
            )
        for name in ("prompt_tokens_per_second", "output_tokens_per_second"):
            rate = getattr(self, name)
            if type(rate) is not int or not 0 <= rate <= 1_000_000:
                raise ValueError(
                    f"pr_automation.fallback.{name} must be a whole number from 0 to 1000000"
                )
        # One without the other is half a deadline: a request whose reading is scaled but
        # whose answer is not would be cut off mid-reasoning exactly as before.
        if (self.prompt_tokens_per_second == 0) != (self.output_tokens_per_second == 0):
            raise ValueError(
                "pr_automation.fallback.prompt_tokens_per_second and output_tokens_per_second"
                " must both be set, or both be 0 for the fixed timeout_seconds"
            )
        if type(self.slot_wait_seconds) is not int or not 0 <= self.slot_wait_seconds <= 3600:
            raise ValueError(
                "pr_automation.fallback.slot_wait_seconds must be a whole number from 0 to 3600"
            )
        if type(self.source_context) is not bool:
            raise ValueError("pr_automation.fallback.source_context must be true or false")
        if type(self.max_source_chars) is not int or self.max_source_chars < 1000:
            raise ValueError(
                "pr_automation.fallback.max_source_chars must be a whole number, at least 1000"
            )
        if type(self.max_source_files) is not int or not 1 <= self.max_source_files <= 300:
            raise ValueError(
                "pr_automation.fallback.max_source_files must be a whole number from 1 to 300"
            )
        if type(self.max_source_file_bytes) is not int or self.max_source_file_bytes < 1000:
            raise ValueError(
                "pr_automation.fallback.max_source_file_bytes must be a whole number >= 1000"
            )
