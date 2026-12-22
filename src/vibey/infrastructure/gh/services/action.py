# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Install the git hooks that enforce the automation into a consuming repository.

Installing is deliberately additive. A repository that already has its own `pre-push` or
`commit-msg` keeps it: the existing hook is moved aside to `<name>.local` and the
installed hook chains to it. Adopting this should never silently discard checks somebody
else thought were important.
"""

from __future__ import annotations

import dataclasses
import json
import re
import shlex
import shutil
import stat
import subprocess
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from vibey.infrastructure.gh.models.fallback_pin import FallbackPin
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.automation_bootstrap_gate import AutomationBootstrapGate
from vibey.infrastructure.gh.services.dependabot import Dependabot
from vibey.infrastructure.gh.services.fallback_pin_resolver import FallbackPinResolver
from vibey.infrastructure.gh.services.hook_inspector import HookInspector
from vibey.infrastructure.gh.services.hooks_self_source import HooksSelfSource
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.action_interface import ActionInterface
from vibey.infrastructure.gh.services.pr_af_local_model import PrAfLocalModel
from vibey.infrastructure.gh.services.review_contract import ReviewContract


@dataclass
class Action(ActionInterface):
    TEMPLATES = Path(__file__).parent.parent / "templates" / "githooks"

    WORKFLOWS = Path(__file__).parent.parent / "templates" / "workflows"

    PACKAGED_RELEASE_ASSETS = Path(__file__).parent.parent / "templates" / "release"

    SOURCE_RELEASE_ASSETS = Path(__file__).resolve().parents[5] / "docs"

    WORKFLOWS_DIR = ".github/workflows"

    RELEASE_ASSETS_DIR = ".github/vibey-gh/release"

    HOOKS = ("commit-msg", "pre-push")

    HOOKS_DIR = ".githooks"

    GITATTRIBUTES = ".gitattributes"

    UNION_MARKER = "# vibey-gh: append-only files merge instead of conflicting"

    FALLBACK_DISTRIBUTION = "vibey-engine"

    FALLBACK_PLACEHOLDER = "__VIBEY_GH_FALLBACK_PACKAGE__"

    FALLBACK_INSTALL = f"python -m pip install --quiet {FALLBACK_DISTRIBUTION}\n"

    PROMOTION_SCHEDULE = '  schedule:\n    - cron: "17 8 * * 1"\n'

    @staticmethod
    def _promotion_schedules(text: str, schedules: tuple[str, ...]) -> str:
        """The promotion template's `schedule` block with `[promotion] schedules` in place of
        the default: one `- cron:` line each, or no block at all for an empty list (the
        workflow then follows the merge train and a manual dispatch alone).

        Module-level beside `FALLBACK_INSTALL` for the reason `_fallback_install` is: a pure
        rewrite of one template line, called from the one renderer."""
        if Action.PROMOTION_SCHEDULE not in text:
            return text
        lines = "".join(f'    - cron: "{cron}"\n' for cron in schedules)
        return text.replace(Action.PROMOTION_SCHEDULE, f"  schedule:\n{lines}" if schedules else "")

    @staticmethod
    def _fallback_install(cfg: GhConfig) -> str:
        """The floating fallback install line for `cfg`'s distribution."""
        return f"python -m pip install --quiet {cfg.fallback_package}\n"

    @staticmethod
    def render_hook(source: Path, cfg: GhConfig) -> str:
        """A git hook template with this repository's values substituted in.

        Hooks are otherwise copied verbatim, and `installed` compares them byte-for-byte
        against this function's output rather than against the raw template -- so a rendered
        hook is still exactly reproducible, which is the property the drift check needs.
        """
        return source.read_text(encoding="utf-8").replace(
            Action.FALLBACK_PLACEHOLDER, cfg.fallback_package
        )

    hook: str
    outcome: str  # installed | updated | unchanged | chained

    @staticmethod
    def _executable(path: Path) -> None:
        path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    @staticmethod
    def _managed_workflows(cfg: GhConfig) -> list[Path]:
        """The workflow templates this repository has asked to be responsible for.

        A repository that already has its own richer workflows sets `install.workflows = []`
        and takes only the hooks and the CLI. Without this, `check` would fail forever on
        workflows it never wanted — and a check that cannot pass is a check people route
        around.
        """
        every = sorted(Action.WORKFLOWS.glob("*.yml"))
        if cfg.managed_workflows is None:
            return every
        wanted = set(cfg.managed_workflows)
        return [p for p in every if p.name in wanted]

    @staticmethod
    def _release_assets(cfg: GhConfig) -> list[tuple[Path, str]]:
        """Theme files installed only with the release-surfaces workflow.

        Source checkouts use ``docs`` directly; wheels force-include the same bytes beside
        the workflow templates. This keeps one authored copy while making installed projects
        self-contained and independent of the vibey-gh repository.
        """
        if not any(path.name == "release-surfaces.yml" for path in Action._managed_workflows(cfg)):
            return []
        if Action.PACKAGED_RELEASE_ASSETS.is_dir():
            return [
                (Action.PACKAGED_RELEASE_ASSETS / "vibey.css", "vibey.css"),
                (Action.PACKAGED_RELEASE_ASSETS / "channel.js", "channel.js"),
                (Action.PACKAGED_RELEASE_ASSETS / "math.js", "math.js"),
                (Action.PACKAGED_RELEASE_ASSETS / "analytics.js", "analytics.js"),
                (Action.PACKAGED_RELEASE_ASSETS / "consent.js", "consent.js"),
            ]
        return [
            (Action.SOURCE_RELEASE_ASSETS / "stylesheets" / "vibey.css", "vibey.css"),
            (Action.SOURCE_RELEASE_ASSETS / "javascripts" / "channel.js", "channel.js"),
            (Action.SOURCE_RELEASE_ASSETS / "javascripts" / "math.js", "math.js"),
            (Action.SOURCE_RELEASE_ASSETS / "javascripts" / "analytics.js", "analytics.js"),
            (Action.SOURCE_RELEASE_ASSETS / "javascripts" / "consent.js", "consent.js"),
        ]

    @staticmethod
    def _favicon_links(spec: str) -> str:
        """Favicon <link> tags for a spec that is either emoji or a URL/path.

        One or two emoji become a crisp zero-asset SVG data URI (the same URI serves
        apple-touch-icon so pinned tabs and home screens match); anything that looks like a
        URL or a file path is used verbatim. Computed once at render time so static pages —
        the channel index — carry it without any runtime step.
        """
        import html as _html
        import urllib.parse as _up

        spec = spec.strip()
        if not spec:
            return ""
        if spec.startswith(("http://", "https://", "/")) or "." in spec.split("/")[-1]:
            return f'<link rel="icon" href="{_html.escape(spec, quote=True)}">'
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
            f'<text y="0.9em" font-size="90">{_html.escape(spec)}</text></svg>'
        )
        uri = "data:image/svg+xml," + _up.quote(svg)
        return f'<link rel="icon" href="{uri}"><link rel="apple-touch-icon" href="{uri}">'

    @staticmethod
    def _site_root_files_block(paths: tuple[str, ...]) -> str:
        """Shell lines copying declared files by basename into the Pages root.

        The placeholder stands alone on its own indented line in the template, so the
        first emitted line inherits that indent and the join below supplies the same
        ten spaces to every following line; body lines carry only their own two extra
        spaces. Paths are shell-quoted at render time;
        `load_config` has already refused anything outside the repository or carrying
        whitespace or shell metacharacters. A declared file missing from the checkout
        fails the deploy: verification that silently stops being served is worse than
        a red build.
        """
        indent = " " * 10
        if not paths:
            return "# No documentation.site_root_files declared; nothing to copy."
        lines = []
        for path in paths:
            name = PurePosixPath(path).name
            quoted = shlex.quote(path)
            lines.append(f"if [ -f {quoted} ]; then")
            lines.append(f"  cp {quoted} pages/")
            lines.append(f"  echo {shlex.quote(f'site root: published {name}')}")
            lines.append("else")
            lines.append(
                f"  echo {shlex.quote('::error::documentation.site_root_files names ' + path + ' which is not in this checkout; refusing to publish without it.')}"
            )
            lines.append("  exit 1")
            lines.append("fi")
        return f"\n{indent}".join(lines)

    @staticmethod
    def _strip_trailing_space(text: str) -> str:
        """Remove trailing whitespace from every rendered line.

        Substitution creates it even though no template contains any. A placeholder that
        renders empty mid-line -- `__VIBEY_GH_DOC_SITE_REQUIREMENTS__` with the default empty
        `site_requirements`, for instance -- leaves the space that separated it from the
        previous argument dangling at end of line.

        That is not cosmetic. `installed()` compares managed files against the template
        byte-for-byte, and the near-universal `trailing-whitespace` pre-commit hook strips the
        space on the adopting repository's next commit. The file then reads as out of date,
        `check` fails, and the pre-push hook refuses the push -- a formatting hook silently
        breaking provenance, surfacing at `git push` with no visible connection to its cause.
        Hit on five repositories adopting 1.38.0.

        Done here rather than per placeholder so no future one can reintroduce it.
        """
        return "\n".join(line.rstrip() for line in text.split("\n"))

    @staticmethod
    def rerender_version_pinned(
        cfg: GhConfig, *, fallback_pin: FallbackPin | None = None
    ) -> list[str]:
        """Rewrite every managed workflow whose rendered text the version just changed.

        In the repository that IS the fallback distribution, `[install] pin_version` renders
        `<fallback_package>==<this repository's version>` into each managed workflow, so the
        deployed copies are a FUNCTION of `[project] version`.
        Bump the version without re-rendering and every one of them pins the release before
        the one being cut -- and the drift check that CI runs against the deployed copies then
        fails on the release commit itself, blocking the promotion that produced it.

        That is the same failure the `uv lock` re-run in `versioning.apply_version` exists to
        prevent, so it is fixed the same way and in the same place: atomically with the bump,
        not as a step in a runbook somebody has to remember. Returns the repository-relative
        paths actually rewritten, so a bump that changes nothing reports nothing.

        A repository that has not turned the pin on renders nothing from the version, and this
        returns an empty list without touching a file. Neither does an adopter whose pin is the
        installed release `vibey-gh` runs from: its own version decides nothing in these files,
        and re-rendering on its bump would fold a tooling upgrade into a release commit that
        never asked for one. `vibey-gh install` is where that pin moves, as its own diff.
        """
        pin = fallback_pin or FallbackPinResolver().resolve(cfg)
        if not pin.from_repository:
            return []
        rewritten: list[str] = []
        wf_target = cfg.root / Action.WORKFLOWS_DIR
        for source in Action._managed_workflows(cfg):
            dest = wf_target / source.name
            if not dest.is_file():
                continue
            wanted = Action.render_workflow(source, cfg, fallback_pin=pin)
            if dest.read_text(encoding="utf-8") == wanted:
                continue
            dest.write_text(wanted, encoding="utf-8")
            rewritten.append(dest.relative_to(cfg.root).as_posix())
        return rewritten

    @staticmethod
    def with_sovereign_fallback(workflow: str) -> str:
        """`workflow` with a second local lane that runs AFTER the paid review.

        A job's `needs` cannot change at run time, so asking the paid reviewer first needs
        a job of its own behind it. It is copied from `review-sovereign`, never written
        twice: only its name, what it waits for and when it runs differ. The gate then
        reads whichever of the two ran. A workflow without the lane is returned unchanged.
        """
        lane = re.search(r"(?m)^  review-sovereign:\n(?:(?:    .*)?\n)+", workflow)
        gate = workflow.find("\n  gate:\n")
        if lane is None or gate < 0:
            return workflow
        job = lane.group(0).rstrip() + "\n"
        for old, new in (
            ("  review-sovereign:\n", "  review-sovereign-fallback:\n"),
            ("    name: Sovereign diff review\n", "    name: Sovereign review (paid fallback)\n"),
            ("    needs: evaluate\n", "    needs: [evaluate, review]\n"),
            (
                "      needs.evaluate.outputs.sovereign_lane == 'true' &&\n",
                "      always() && !cancelled() && needs.evaluate.result == 'success' &&\n"
                "      needs.evaluate.outputs.sovereign_fallback == 'true' &&\n"
                "      needs.review.outputs.passed == '' &&\n"
                "      needs.review.outputs.answered != 'true' &&\n",
            ),
        ):
            if old not in job:
                raise ValueError(f"the sovereign lane has no {old.strip()!r} to copy from")
            job = job.replace(old, new, 1)

        head, tail = workflow[:gate], workflow[gate:]
        tail = tail.replace(
            "        review-sovereign,\n",
            "        review-sovereign,\n        review-sovereign-fallback,\n",
            1,
        )
        tail = re.sub(
            r"needs\.review-sovereign\.outputs\.(\w+)",
            r"needs.review-sovereign.outputs.\1 || needs.review-sovereign-fallback.outputs.\1",
            tail,
        )
        tail = tail.replace(
            "${{ needs.review-sovereign.result }}",
            "${{ needs.review-sovereign.result == 'skipped' && "
            "needs.review-sovereign-fallback.result || needs.review-sovereign.result }}",
        )
        return head.rstrip() + "\n\n" + job + tail

    @staticmethod
    def render_workflow(
        source: Path, cfg: GhConfig, *, fallback_pin: FallbackPin | None = None
    ) -> str:
        """`source` with this repository's values substituted in.

        `fallback_pin` is the resolved `[install] pin_version` pin. A caller rendering many
        templates resolves it once and passes it to each, so they all agree; omitted, it is
        resolved here against the running interpreter.
        """
        wanted = source.read_text(encoding="utf-8")
        if cfg.pr_automation.paid_review and cfg.pr_automation.paid_review_first:
            # Before any value is substituted, so the copy is rendered like its original.
            wanted = Action.with_sovereign_fallback(wanted)
        wanted = wanted.replace("__VIBEY_GH_INTEGRATION_BRANCH__", cfg.integration_branch)
        wanted = wanted.replace("__VIBEY_GH_RELEASE_BRANCH__", cfg.release_branch)
        wanted = wanted.replace("__VIBEY_GH_MODEL__", cfg.pr_automation.model)
        wanted = wanted.replace(
            "__VIBEY_GH_REVIEW_MAX_TURNS__", str(cfg.pr_automation.review_max_turns)
        )
        wanted = wanted.replace(
            "__VIBEY_GH_REVIEW_SCHEMA__",
            json.dumps(
                ReviewContract.review_contract().json_schema(), separators=(",", ":")
            ).replace("'", r"\u0027"),
        )
        wanted = wanted.replace(
            "__VIBEY_GH_REVIEW_WIDER_SCHEMA__",
            json.dumps(
                ReviewContract.review_contract().json_schema(
                    [ReviewContract.REQUIRES_WIDER_CONTEXT]
                ),
                separators=(",", ":"),
            ).replace("'", r"\u0027"),
        )
        # Every workflow name the chain depends on, from one source: a template's own
        # `name:` and the `workflow_run` triggers that watch it render from the same
        # field, so a rename can never leave a trigger pointing at a workflow that no
        # longer answers to that name.
        for field in dataclasses.fields(cfg.workflow_names):
            wanted = wanted.replace(
                f"__VIBEY_GH_WF_{field.name.upper()}__",
                getattr(cfg.workflow_names, field.name),
            )
        # The secret's NAME, rendered inside `${{ secrets.… }}`. `AiConfig` has already refused
        # anything that is not a bare secret identifier, so this cannot close the expression.
        wanted = wanted.replace("__VIBEY_GH_AI_AUTH_SECRET__", cfg.ai.auth_secret)
        # Which action input carries it: the API key, or a subscription OAuth token.
        wanted = wanted.replace(
            "__VIBEY_GH_AI_AUTH_INPUT__",
            "claude_code_oauth_token" if cfg.ai.auth == "oauth" else "anthropic_api_key",
        )
        # A subscription token is the operator's own credential, so the paid review that holds
        # it never runs for a fork or an untrusted author; an API key keeps the wider scope.
        wanted = wanted.replace(
            "__VIBEY_GH_PAID_REVIEW_SCOPE__",
            (
                "needs.evaluate.outputs.fork != 'true' && needs.evaluate.outputs.trusted == 'true' &&"
                if cfg.ai.auth == "oauth"
                else "true &&"
            ),
        )
        # An endpoint override is emitted as a whole `env:` block or not at all: an empty
        # `ANTHROPIC_BASE_URL` is not the same as an absent one, and would point Claude Code at
        # nothing rather than at its default. Both header conventions are filled from the one
        # secret, since Claude Code sends `x-api-key` while some gateways read `Authorization`.
        wanted = wanted.replace(
            "        # __VIBEY_GH_AI_ENV__",
            (
                "        env:\n"
                f"          ANTHROPIC_BASE_URL: {json.dumps(cfg.ai.base_url)}\n"
                "          ANTHROPIC_AUTH_TOKEN: ${{ secrets." + cfg.ai.auth_secret + " }}"
                if cfg.ai.base_url
                else "        # ai: the default Anthropic endpoint"
            ),
        )
        # The local review fallback. `enabled` renders as a literal `true`/`false` into the
        # job's `if:`, so a repository that has not opted in emits a job GitHub always skips
        # rather than one that fails looking for a runner label nobody registered.
        fallback = cfg.pr_automation.fallback
        wanted = wanted.replace(
            "__VIBEY_GH_FALLBACK_ENABLED__", "true" if fallback.enabled else "false"
        )
        wanted = wanted.replace(
            "__VIBEY_GH_ISSUE_FALLBACK_ENABLED__",
            "true" if cfg.issue_automation.fallback_enabled else "false",
        )
        wanted = wanted.replace(
            "__VIBEY_GH_FALLBACK_TRUSTED_ONLY__", "true" if fallback.trusted_only else "false"
        )
        # Where the sovereign lane runs: the self-hosted label, or one GitHub-hosted runner
        # (config refuses anything but a plain label), and whether the job must start its own
        # model because no local endpoint exists there.
        wanted = wanted.replace(
            "__VIBEY_GH_FALLBACK_RUNS_ON__",
            fallback.runs_on or f"[self-hosted, {fallback.runner_label}]",
        )
        wanted = wanted.replace(
            "__VIBEY_GH_FALLBACK_HOSTED__", "true" if fallback.runs_on else "false"
        )
        # The paid declarations (8.b), each a literal `true`/`false`: at the head of its paid
        # job's `if:` -- review, repair, conflict resolution -- so an undeclared repository's
        # workflow never schedules the paid call at all, and in the steps that report what
        # that leaves to a person.
        for marker, declared in (
            ("__VIBEY_GH_PAID_REVIEW__", cfg.pr_automation.paid_review),
            ("__VIBEY_GH_PAID_REPAIR__", cfg.pr_automation.paid_repair),
            ("__VIBEY_GH_PAID_CONFLICT_RESOLUTION__", cfg.pr_automation.paid_conflict_resolution),
        ):
            wanted = wanted.replace(marker, "true" if declared else "false")
        # The paid reviewer asked first (`paid_review_first`): whether its credential is
        # defined, as a bare true or false -- the value never reaches the step. Without both
        # declarations the secret is not named at all.
        first = cfg.pr_automation.paid_review and cfg.pr_automation.paid_review_first
        for marker, value in (
            ("__VIBEY_GH_PAID_FIRST__", "true" if first else "false"),
            (
                "__VIBEY_GH_PAID_CREDENTIAL__",
                "${{ secrets." + cfg.ai.auth_secret + " != '' }}" if first else "false",
            ),
            ("__VIBEY_GH_PAID_TRUSTED_ONLY__", "true" if cfg.ai.auth == "oauth" else "false"),
        ):
            wanted = wanted.replace(marker, value)
        # The open-weights repair (#1400): its declaration at the head of its jobs' `if:`, like
        # the paid ones, and the values its job renders -- each already refused by config unless
        # it is one runner label, model names, or a bounded whole number.
        repair = cfg.pr_automation.sovereign_repair
        for marker, value in (
            ("__VIBEY_GH_SOVEREIGN_REPAIR__", "true" if repair.enabled else "false"),
            ("__VIBEY_GH_SOVEREIGN_REPAIR_RUNS_ON__", repair.runs_on),
            ("__VIBEY_GH_SOVEREIGN_REPAIR_MODELS__", " ".join(repair.models)),
            ("__VIBEY_GH_SOVEREIGN_REPAIR_MAX_TURNS__", str(repair.max_turns)),
            ("__VIBEY_GH_SOVEREIGN_REPAIR_TIMEOUT_MINUTES__", str(repair.timeout_minutes)),
        ):
            wanted = wanted.replace(marker, value)
        # One quoted scalar: the step word-splits it, and config has already refused any entry
        # that is not a plain repository-relative path.
        wanted = wanted.replace(
            "__VIBEY_GH_FALLBACK_CONTEXT_PATHS__", json.dumps(" ".join(fallback.context_paths))
        )
        # pr-af, the declared third-party reviewer. Its `ref` is a commit, not a branch, and
        # `default` is true only when the repository also switched it on: a job whose
        # declaration is false must never be scheduled or read the router's secret.
        pr_af = cfg.pr_automation.pr_af
        pr_af_default = pr_af.enabled and pr_af.default
        pr_af_local = PrAfLocalModel(cfg)
        # The host venue reads the router secret only when it reviews on the router. A local
        # host renders no reference to it at all, so the job cannot be handed a key it must not use.
        host_key = (
            "${{ secrets." + pr_af.openrouter_secret + " }}"
            if pr_af.host_provider == "openrouter"
            else '""'
        )
        # Whether a host-venue verdict must defer to the fallback for a PASS: a local model may
        # block the gate but only passes it alone if the repository says so. Rendered as an
        # expression (or the literal false) so the gate's script need not carry the condition.
        local_defers = (
            "${{ needs.review-pr-af-host.outputs.venue == 'host' }}"
            if pr_af.host_provider == "local" and not pr_af.local_verdict_passes
            else "false"
        )
        for marker, value in (
            ("__VIBEY_GH_PR_AF_ENABLED__", "true" if pr_af.enabled else "false"),
            ("__VIBEY_GH_PR_AF_HOSTED_ENABLED__", "true" if pr_af.hosted_enabled else "false"),
            ("__VIBEY_GH_PR_AF_HOST_PROVIDER__", pr_af.host_provider),
            ("__VIBEY_GH_PR_AF_LOCAL_DEFERS__", local_defers),
            ("__VIBEY_GH_PR_AF_HOST_KEY__", host_key),
            ("__VIBEY_GH_PR_AF_LOCAL_MODEL__", pr_af_local.model),
            ("__VIBEY_GH_PR_AF_LOCAL_URL__", pr_af_local.base_url.rstrip("/")),
            ("__VIBEY_GH_PR_AF_DEFAULT__", "true" if pr_af_default else "false"),
            ("__VIBEY_GH_PR_AF_HOST_ENABLED__", "true" if pr_af.host_enabled else "false"),
            ("__VIBEY_GH_PR_AF_REPOSITORY__", pr_af.repository),
            ("__VIBEY_GH_PR_AF_REF__", pr_af.ref),
            ("__VIBEY_GH_PR_AF_RUNS_ON__", pr_af.runs_on),
            (
                "__VIBEY_GH_PR_AF_HOST_RUNS_ON__",
                f"[self-hosted, {fallback.runner_label}]",
            ),
            ("__VIBEY_GH_PR_AF_MODEL__", pr_af.model),
            ("__VIBEY_GH_PR_AF_DEPTH__", pr_af.depth),
            ("__VIBEY_GH_PR_AF_MAX_COST_USD__", str(pr_af.max_cost_usd)),
            ("__VIBEY_GH_PR_AF_MAX_DURATION_SECONDS__", str(pr_af.max_duration_seconds)),
            ("__VIBEY_GH_PR_AF_TIMEOUT_MINUTES__", str(pr_af.timeout_minutes)),
            ("__VIBEY_GH_FALLBACK_JOB_TIMEOUT_MINUTES__", str(fallback.job_timeout_minutes)),
            ("__VIBEY_GH_PR_AF_SECRET__", pr_af.openrouter_secret),
        ):
            wanted = wanted.replace(marker, value)
        wanted = wanted.replace("__VIBEY_GH_FALLBACK_RUNNER_LABEL__", fallback.runner_label)
        wanted = wanted.replace("__VIBEY_GH_FALLBACK_MODEL__", fallback.model)
        wanted = wanted.replace("__VIBEY_GH_FALLBACK_BASE_URL__", fallback.base_url)
        wanted = wanted.replace(
            "__VIBEY_GH_FALLBACK_MAX_DIFF_CHARS__", str(fallback.max_diff_chars)
        )
        wanted = wanted.replace(
            "__VIBEY_GH_FALLBACK_MAX_DOCUMENT_CHARS__", str(fallback.max_document_chars)
        )
        wanted = wanted.replace(
            "__VIBEY_GH_FALLBACK_TIMEOUT_SECONDS__", str(fallback.timeout_seconds)
        )
        # The model's declared window (#1090): what a local request is sized to fit, and refused
        # over, rather than a number compiled into the sizer.
        wanted = wanted.replace(
            "__VIBEY_GH_FALLBACK_CONTEXT_WINDOW__", str(fallback.context_window)
        )
        wanted = wanted.replace(
            "__VIBEY_GH_FALLBACK_REASONING_RESERVE__", str(fallback.reasoning_reserve_tokens)
        )
        wanted = wanted.replace(
            "__VIBEY_GH_FALLBACK_CHARS_PER_TOKEN__", str(fallback.chars_per_token)
        )
        wanted = wanted.replace("__VIBEY_GH_FALLBACK_THINK__", fallback.think)
        # How a diff too large for one request is reviewed in parts, and how a transport
        # failure is retried: bounds the lane declares rather than numbers the step compiles in.
        wanted = wanted.replace("__VIBEY_GH_FALLBACK_MAX_CHUNKS__", str(fallback.max_chunks))
        # A switch, rendered as whichever of its two spellings the repository declares.
        wanted = wanted.replace(
            "__VIBEY_GH_FALLBACK_SPLIT_ADDED_HUNKS__",
            "--split-added-hunks" if fallback.split_added_hunks else "--no-split-added-hunks",
        )
        wanted = wanted.replace("__VIBEY_GH_FALLBACK_RETRIES__", str(fallback.retries))
        # The reference channel: whether the changed files' head text is fetched and shown, and
        # its bounds. A literal `true`/`false` for the fetch step's `if:` and the review step's
        # test; the patterns one quoted scalar the step word-splits, already held by config to
        # characters a shell `case` pattern reads as nothing else.
        wanted = wanted.replace(
            "__VIBEY_GH_FALLBACK_SOURCE_CONTEXT__", "true" if fallback.source_context else "false"
        )
        wanted = wanted.replace(
            "__VIBEY_GH_FALLBACK_MAX_SOURCE_CHARS__", str(fallback.max_source_chars)
        )
        wanted = wanted.replace(
            "__VIBEY_GH_FALLBACK_MAX_SOURCE_FILES__", str(fallback.max_source_files)
        )
        wanted = wanted.replace(
            "__VIBEY_GH_FALLBACK_MAX_SOURCE_FILE_BYTES__", str(fallback.max_source_file_bytes)
        )
        wanted = wanted.replace(
            "__VIBEY_GH_FALLBACK_SOURCE_EXCLUDE__", json.dumps(" ".join(fallback.source_exclude))
        )
        wanted = wanted.replace(
            "__VIBEY_GH_FALLBACK_RETRY_BACKOFF_SECONDS__", str(fallback.retry_backoff_seconds)
        )
        # Each request's deadline scaled with its size at the host's measured rates, and the
        # wait for the model to come free before it is sent: declared, never compiled in.
        wanted = wanted.replace(
            "__VIBEY_GH_FALLBACK_PROMPT_TOKENS_PER_SECOND__", str(fallback.prompt_tokens_per_second)
        )
        wanted = wanted.replace(
            "__VIBEY_GH_FALLBACK_OUTPUT_TOKENS_PER_SECOND__", str(fallback.output_tokens_per_second)
        )
        wanted = wanted.replace(
            "__VIBEY_GH_FALLBACK_SLOT_WAIT_SECONDS__", str(fallback.slot_wait_seconds)
        )
        wanted = wanted.replace(
            "__VIBEY_GH_SANITIZED_PROGRESS__",
            "true" if cfg.pr_automation.observability.sanitized_progress else "false",
        )
        wanted = wanted.replace(
            "__VIBEY_GH_ARCHIVE_EXECUTION_FILE__",
            "true" if cfg.pr_automation.observability.archive_execution_file else "false",
        )
        wanted = wanted.replace(
            "__VIBEY_GH_ALLOW_PRIVATE_FULL_OUTPUT__",
            "true" if cfg.pr_automation.observability.allow_private_full_output else "false",
        )
        wanted = wanted.replace(
            "__VIBEY_GH_NORMALISE_SUBJECTS__",
            "true" if cfg.pr_automation.normalise_commit_subjects else "false",
        )
        wanted = wanted.replace(
            "__VIBEY_GH_SYNC_ENABLED__", "true" if cfg.branch_sync.enabled else "false"
        )
        talk = cfg.conversation
        wanted = wanted.replace(
            "__VIBEY_GH_CONVERSATION_ENABLED__", "true" if talk.enabled else "false"
        )
        # The cheap filter admits the trigger and every legacy handle, so a comment that still
        # says `@vibey-gh` reaches `conversation evaluate`, which answers it with a warning.
        mention = " || ".join(
            f"contains(github.event.comment.body, '{handle}')"
            for handle in (talk.trigger, *talk.legacy_triggers)
        )
        wanted = wanted.replace(
            "contains(github.event.comment.body, '__VIBEY_GH_CONVERSATION_TRIGGER__')",
            f"({mention})",
        )
        wanted = wanted.replace("__VIBEY_GH_CONVERSATION_TRIGGER__", talk.trigger)
        wanted = wanted.replace("__VIBEY_GH_CONVERSATION_MODEL__", talk.model)
        issues = cfg.issue_automation
        wanted = wanted.replace("__VIBEY_GH_ISSUE_ENABLED__", "true" if issues.enabled else "false")
        wanted = wanted.replace("__VIBEY_GH_ISSUE_MODEL__", issues.model)
        wanted = wanted.replace("__VIBEY_GH_ISSUE_MAX_TURNS__", str(issues.max_turns))
        wanted = wanted.replace("__VIBEY_GH_ISSUE_BRANCH_PREFIX__", issues.branch_prefix)
        wanted = wanted.replace("__VIBEY_GH_ISSUE_LABEL__", issues.required_label)
        wanted = wanted.replace(
            "__VIBEY_GH_ISSUE_OPEN_PR__", "true" if issues.open_pull_request else "false"
        )
        wanted = wanted.replace(
            "__VIBEY_GH_ISSUE_DRAFT_PR__", "true" if issues.draft_pull_request else "false"
        )
        wanted = wanted.replace(
            "  # __VIBEY_GH_ISSUE_SCHEDULE__",
            (
                '  schedule:\n    - cron: "19 */12 * * *"'
                if issues.retain_schedule_backstop
                else "  # schedule backstop disabled by .vibey-gh.toml"
            ),
        )
        wanted = wanted.replace(
            "__VIBEY_GH_PROFILE_ENABLED__",
            "true" if cfg.repository_profile.enabled else "false",
        )
        wanted = wanted.replace(
            "__VIBEY_GH_RULESETS_ENABLED__",
            "true" if cfg.rulesets.enabled else "false",
        )
        wanted = wanted.replace(
            "__VIBEY_GH_SKIP_MARKERS_ENABLED__",
            "true" if cfg.skip_markers.enabled else "false",
        )
        wanted = wanted.replace(
            "__VIBEY_GH_CHANGELOG_ENABLED__",
            "true" if cfg.changelog.enabled else "false",
        )
        wanted = wanted.replace(
            "__VIBEY_GH_BRANCH_HEALTH_ENABLED__",
            "true" if cfg.branch_health.enabled else "false",
        )
        wanted = wanted.replace(
            "__VIBEY_GH_PROFILE_DESCRIPTION__",
            json.dumps(cfg.repository_profile.description),
        )
        wanted = wanted.replace(
            "__VIBEY_GH_PROFILE_TOPICS__",
            json.dumps({"names": list(cfg.repository_profile.topics)}, separators=(",", ":")),
        )
        # Sent, and then verified, only when declared: an empty value means "not managed", and
        # sending one would ask the forge to set the setting to nothing.
        profile_settings = cfg.repository_profile.settings()
        wanted = wanted.replace(
            "__VIBEY_GH_PROFILE_SETTINGS__",
            json.dumps(profile_settings, separators=(",", ":")),
        )
        wanted = wanted.replace(
            "__VIBEY_GH_DOCUMENTATION_AI__",
            "true" if cfg.documentation.ai_maintenance else "false",
        )
        wanted = wanted.replace("__VIBEY_GH_DOCUMENTATION_MODEL__", cfg.documentation.model)
        wanted = wanted.replace(
            "__VIBEY_GH_DOC_PRODUCTION_LABEL__", cfg.documentation.production_label
        )
        wanted = wanted.replace("__VIBEY_GH_DOC_PREVIEW_LABEL__", cfg.documentation.preview_label)
        wanted = wanted.replace(
            "__VIBEY_GH_DOC_GOOGLE_ANALYTICS_ID__", cfg.documentation.google_analytics_id
        )
        # Shell-quoted because these land verbatim in a `pip install` line. A requirement may
        # legitimately carry spaces and brackets (`mkdocs-material[imaging] >= 9.5`), which
        # would otherwise split into several arguments or be read as a glob.
        wanted = wanted.replace(
            "__VIBEY_GH_DOC_SITE_REQUIREMENTS__",
            " ".join(shlex.quote(value) for value in cfg.documentation.site_requirements),
        )
        wanted = wanted.replace(
            "__VIBEY_GH_DOC_REQUIREMENTS_FILE__", cfg.documentation.site_requirements_file
        )
        wanted = wanted.replace(
            "__VIBEY_GH_PROPERDOCS_VERSION__", cfg.documentation.properdocs_version
        )
        wanted = wanted.replace(
            "__VIBEY_GH_DOC_GOVERNANCE_SOURCE__", cfg.documentation.governance_source
        )
        wanted = wanted.replace("__VIBEY_GH_DOC_CORPUS_INDEX__", cfg.documentation.corpus_index)
        docs = cfg.documentation
        wanted = wanted.replace("__VIBEY_GH_DOC_FAVICON__", docs.favicon)
        wanted = wanted.replace(
            "__VIBEY_GH_DOC_FAVICON_LINKS__", Action._favicon_links(docs.favicon)
        )
        wanted = wanted.replace("__VIBEY_GH_DOC_OG_IMAGE__", docs.og_image)
        wanted = wanted.replace("__VIBEY_GH_DOC_TWITTER_SITE__", docs.twitter_site)
        wanted = wanted.replace("__VIBEY_GH_DOC_TWITTER_CREATOR__", docs.twitter_creator)
        wanted = wanted.replace("__VIBEY_GH_DOC_KEYWORDS__", ",".join(docs.keywords))
        wanted = wanted.replace("__VIBEY_GH_DOC_AUTHOR__", docs.author)
        # The paper's provenance: who to write to, where they are, where they publish. These
        # three become arguments of a shell command in the rendered workflow, so each is
        # quoted for the shell here; an affiliation such as O'Reilly must neither break the
        # command nor be able to add to it. The markers therefore stand bare in the template.
        wanted = wanted.replace("__VIBEY_GH_DOC_AUTHOR_EMAIL__", shlex.quote(docs.author_email))
        wanted = wanted.replace(
            "__VIBEY_GH_DOC_AUTHOR_AFFILIATION__", shlex.quote(docs.author_affiliation)
        )
        wanted = wanted.replace("__VIBEY_GH_DOC_AUTHOR_URL__", shlex.quote(docs.author_url))
        wanted = wanted.replace("__VIBEY_GH_DOC_PAPER_GATE__", shlex.quote(docs.paper_gate))
        wanted = wanted.replace("__VIBEY_GH_DOC_FUNDING_BITCOIN__", docs.funding_bitcoin)
        wanted = wanted.replace("__VIBEY_GH_DOC_FUNDING_MONERO__", docs.funding_monero)
        wanted = wanted.replace("__VIBEY_GH_DOC_FUNDING_ETHEREUM__", docs.funding_ethereum)
        wanted = wanted.replace("__VIBEY_GH_DOC_FUNDING_LABEL__", docs.funding_label)
        wanted = wanted.replace("__VIBEY_GH_DOC_THEME_COLOR__", docs.theme_color)
        wanted = wanted.replace("__VIBEY_GH_DOC_LOCALE__", docs.locale)
        wanted = wanted.replace("__VIBEY_GH_DOC_SITE_VERIFICATION__", docs.google_site_verification)
        wanted = wanted.replace(
            "__VIBEY_GH_DOC_SITE_ROOT_FILES__", Action._site_root_files_block(docs.site_root_files)
        )
        wanted = wanted.replace(
            "__VIBEY_GH_DOC_SITE_VERIFICATION_TAG__",
            (
                (
                    f'<meta name="google-site-verification" content="{docs.google_site_verification}">'
                )
                if docs.google_site_verification
                else ""
            ),
        )
        wanted = wanted.replace(
            "__VIBEY_GH_DOCUMENTATION_FILES__",
            json.dumps(list(cfg.documentation.required_files)),
        )
        for marker, enabled in (
            ("__VIBEY_GH_DOC_ROBOTS__", cfg.documentation.generate_robots),
            ("__VIBEY_GH_DOC_SITEMAP_INDEX__", cfg.documentation.generate_sitemap_index),
            ("__VIBEY_GH_DOC_LLMS__", cfg.documentation.generate_llms_txt),
            ("__VIBEY_GH_DOC_LLMS_FULL__", cfg.documentation.generate_llms_full_txt),
            ("__VIBEY_GH_DOC_JSON_LD__", cfg.documentation.generate_json_ld),
            ("__VIBEY_GH_DOC_COOKIE_CONSENT__", cfg.documentation.cookie_consent),
            ("__VIBEY_GH_DOC_BOOK__", cfg.documentation.generate_book),
            ("__VIBEY_GH_DOC_PAPER__", cfg.documentation.generate_paper),
            ("__VIBEY_GH_DOC_MATH__", cfg.documentation.math),
            ("__VIBEY_GH_DOC_BOTTOM_NAV__", cfg.documentation.bottom_nav),
            ("__VIBEY_GH_DOC_PRODUCTION_INDEX__", cfg.documentation.production_indexing),
            ("__VIBEY_GH_DOC_PREVIEW_INDEX__", cfg.documentation.preview_indexing),
            ("__VIBEY_GH_SOCIAL_SIGNALS__", cfg.social_signals.enabled),
            ("__VIBEY_GH_GITHUB_RELEASE_ENABLED__", cfg.github_release.enabled),
        ):
            wanted = wanted.replace(marker, "true" if enabled else "false")
        wanted = wanted.replace("__VIBEY_GH_RELEASE_TAG_PREFIX__", cfg.github_release.tag_prefix)
        # The announcement webhook's secret NAME, rendered inside `${{ secrets.… }}` and in the
        # step's own "no secret" line. `AnnounceConfig` has refused anything that is not a bare
        # secret identifier, so this can neither close the expression nor extend the command.
        wanted = wanted.replace("__VIBEY_GH_ANNOUNCE_WEBHOOK_SECRET__", cfg.announce.webhook_secret)
        wanted = wanted.replace("__VIBEY_GH_SELF_SOURCE__", cfg.self_source)
        wanted = Action._promotion_schedules(wanted, cfg.promotion_schedules)
        # The workflow templates spell the DEFAULT distribution literally rather than
        # carrying a placeholder, so the shipped YAML stays readable and greppable and the
        # tests that assert on it keep asserting on something. Rewriting the default line to
        # the configured one is a no-op for every repository that agrees with the default,
        # and it must happen before the pin below, which decorates the rendered name.
        wanted = wanted.replace(Action.FALLBACK_INSTALL, Action._fallback_install(cfg))
        pin = fallback_pin or FallbackPinResolver().resolve(cfg)
        if pin.version is not None:
            # Only the floating fallback install is pinned. The self-hosting branch just
            # above it (`pip install --quiet -e .`) must keep installing from source: this
            # repository cannot pin itself to a published release that may not exist yet.
            wanted = wanted.replace(
                Action._fallback_install(cfg),
                f'python -m pip install --quiet "{cfg.fallback_package}=={pin.version}"\n',
            )
        # One marketplace or plugin per line of the action's newline-separated input. A
        # repository-relative marketplace resolves inside the trusted default-branch checkout
        # every plugin-loading job makes at `automation/`, as an absolute path, which is the
        # form the action passes to Claude Code as a local marketplace.
        #
        # Applied to EVERY template, not just pr-evaluate.yml. It was scoped to that one file
        # while the other four hard-coded `github.com/the-vibey-project/vibey-skills.git`, a
        # repository that no longer exists -- so their rendered jobs failed loading plugins
        # before they could answer. Scoping the substitution to one file is also how a
        # placeholder survives into a deployed workflow verbatim, which the drift check cannot
        # see: the deployed copy faithfully matches a render that is itself wrong.
        indent = "\n            "
        marketplaces = [
            entry if entry.startswith("https://") else "${{ github.workspace }}/automation/" + entry
            for entry in cfg.pr_automation.plugin_marketplaces
        ]
        wanted = wanted.replace("__VIBEY_GH_PLUGIN_MARKETPLACES__", indent.join(marketplaces))
        wanted = wanted.replace("__VIBEY_GH_PLUGINS__", indent.join(cfg.pr_automation.plugins))
        wanted = AutomationBootstrapGate().render(wanted, cfg)
        if source.name != "pr-evaluate.yml":
            return Action._strip_trailing_space(wanted)
        workflows = json.dumps(list(cfg.pr_automation.scan_workflows))
        schedule = (
            '  schedule:\n    - cron: "37 */2 * * *"'
            if cfg.pr_automation.retain_schedule_backstop
            else "  # schedule backstop disabled by .vibey-gh.toml"
        )
        return Action._strip_trailing_space(
            wanted.replace("__VIBEY_GH_SCAN_WORKFLOWS__", workflows).replace(
                "  # __VIBEY_GH_SCHEDULE__", schedule
            )
        )

    @staticmethod
    def installation_notices(cfg: GhConfig | None = None) -> tuple[str, ...]:
        """Best-effort secret inventory plus settings the GitHub API cannot infer safely."""
        notices = [
            "enable Actions read/write permissions and allow Actions to create pull requests",
        ]
        required = ["ANTHROPIC_API_KEY", "AUTOMERGE_TOKEN"]
        pr_af = cfg.pr_automation.pr_af if cfg is not None else None
        if pr_af is not None and pr_af.enabled and pr_af.needs_openrouter:
            required.append(pr_af.openrouter_secret)
        try:
            run = subprocess.run(
                ["gh", "secret", "list", "--json", "name"],
                capture_output=True,
                text=True,
                check=False,
            )
        except FileNotFoundError:
            return (*notices, "gh not found; skipping secret/permission checks")
        if run.returncode == 0:
            try:
                present = {str(item["name"]) for item in json.loads(run.stdout)}
            except (json.JSONDecodeError, KeyError, TypeError):
                present = set()
            for name in required:
                if name not in present:
                    notices.append(f"configure repository secret {name}")
        return tuple(notices)

    @staticmethod
    def union_merge_lines(cfg: GhConfig) -> list[str]:
        return [f"{path} merge=union" for path in cfg.union_merge_paths]

    @staticmethod
    def missing_union_merge_lines(cfg: GhConfig) -> list[str]:
        """Which `merge=union` declarations `.gitattributes` does not already carry."""
        path = cfg.root / Action.GITATTRIBUTES
        existing = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
        present = {line.strip() for line in existing}
        return [line for line in Action.union_merge_lines(cfg) if line not in present]

    @staticmethod
    def apply_union_merge(cfg: GhConfig) -> str | None:
        """Append the missing declarations, never rewriting what is already there.

        Every branch appends to the changelog, so two branches almost always touch the same
        lines and every merge strands the others — a conflict that carries no information and
        has to be resolved by hand each time. Git's `union` driver keeps both sides instead.

        It only works from the branch being merged *into*, so this file has to be committed on
        the integration branch to have any effect on the topic branches that follow.

        A repository's own `.gitattributes` is its own: this appends and never rewrites, so an
        adopter's existing rules survive adoption untouched.
        """
        missing = Action.missing_union_merge_lines(cfg)
        if not missing:
            return None
        path = cfg.root / Action.GITATTRIBUTES
        existing = path.read_text(encoding="utf-8") if path.is_file() else ""
        outcome = "updated" if existing else "installed"
        block = "\n".join([Action.UNION_MARKER, *missing])
        if existing and not existing.endswith("\n"):
            existing += "\n"
        prefix = f"{existing}\n" if existing else ""
        path.write_text(f"{prefix}{block}\n", encoding="utf-8")
        return outcome

    @staticmethod
    def install(
        cfg: GhConfig | None = None,
        hooks_path: bool = True,
        *,
        fallback_pin: FallbackPin | None = None,
    ) -> list[Action]:
        cfg = cfg or InfrastructureGhConfig.load_config()
        pin = fallback_pin or FallbackPinResolver().resolve(cfg)
        target = cfg.root / Action.HOOKS_DIR
        target.mkdir(parents=True, exist_ok=True)
        actions: list[Action] = []

        for hook in Action.HOOKS:
            source = Action.TEMPLATES / hook
            dest = target / hook
            wanted = Action.render_hook(source, cfg)

            if dest.exists():
                existing = dest.read_text(encoding="utf-8")
                if existing == wanted:
                    actions.append(Action(hook, "unchanged"))
                    continue
                # Someone else's hook: preserve it and chain rather than overwrite.
                if "vibey-gh" not in existing:
                    local = target / f"{hook}.local"
                    if not local.exists():
                        shutil.move(str(dest), str(local))
                        Action._executable(local)
                        actions.append(Action(hook, "chained"))
                    dest.write_text(wanted, encoding="utf-8")
                    Action._executable(dest)
                    continue
                dest.write_text(wanted, encoding="utf-8")
                Action._executable(dest)
                actions.append(Action(hook, "updated"))
                continue

            dest.write_text(wanted, encoding="utf-8")
            Action._executable(dest)
            actions.append(Action(hook, "installed"))

        # Workflows are copied, not chained: a workflow file is standalone and a stale copy
        # is worse than none, so an out-of-date one is replaced outright.
        wf_target = cfg.root / Action.WORKFLOWS_DIR
        wf_target.mkdir(parents=True, exist_ok=True)
        for source in Action._managed_workflows(cfg):
            dest = wf_target / source.name
            wanted = Action.render_workflow(source, cfg, fallback_pin=pin)
            if dest.exists() and dest.read_text(encoding="utf-8") == wanted:
                actions.append(Action(f"{Action.WORKFLOWS_DIR}/{source.name}", "unchanged"))
                continue
            outcome = "updated" if dest.exists() else "installed"
            dest.write_text(wanted, encoding="utf-8")
            actions.append(Action(f"{Action.WORKFLOWS_DIR}/{source.name}", outcome))

        asset_target = cfg.root / Action.RELEASE_ASSETS_DIR
        for source, name in Action._release_assets(cfg):
            asset_target.mkdir(parents=True, exist_ok=True)
            dest = asset_target / name
            wanted = source.read_text(encoding="utf-8")
            if dest.exists() and dest.read_text(encoding="utf-8") == wanted:
                actions.append(Action(f"{Action.RELEASE_ASSETS_DIR}/{name}", "unchanged"))
                continue
            outcome = "updated" if dest.exists() else "installed"
            dest.write_text(wanted, encoding="utf-8")
            actions.append(Action(f"{Action.RELEASE_ASSETS_DIR}/{name}", outcome))

        # Written only when absent (#273). An existing config belongs to the adopter, and
        # rewriting it here — with string surgery, in a package carrying no YAML dependency —
        # risks turning a lint into an outage. `installed()` reports that case instead, with
        # the exact lines to add.
        config = cfg.root / Dependabot.DEPENDABOT_PATH
        pins = Dependabot.template_actions(Action._managed_workflows(cfg))
        if pins:  # a repository that took no workflows has no managed pins to protect
            if config.exists():
                actions.append(Action(Dependabot.DEPENDABOT_PATH, "unchanged"))
            else:
                config.parent.mkdir(parents=True, exist_ok=True)
                config.write_text(Dependabot.desired_config(pins), encoding="utf-8")
                actions.append(Action(Dependabot.DEPENDABOT_PATH, "installed"))

        attributes = Action.apply_union_merge(cfg)
        actions.append(Action(Action.GITATTRIBUTES, attributes or "unchanged"))

        if hooks_path:
            subprocess.run(
                ["git", "config", "core.hooksPath", Action.HOOKS_DIR],
                cwd=cfg.root,
                check=False,
                capture_output=True,
            )
            # The hooks read this from local git config, not the tracked file (#1292).
            # Reported only when the repository declares it: an adopter that never wrote
            # `[install] self_source` sees no new line and no new local state.
            if HooksSelfSource().declared(cfg) is not None:
                actions.append(Action(HooksSelfSource.KEY, HooksSelfSource().reconcile(cfg)))
        return actions

    @staticmethod
    def installed(
        cfg: GhConfig | None = None,
        local: bool = True,
        *,
        fallback_pin: FallbackPin | None = None,
        frameworks: bool = True,
    ) -> tuple[bool, list[str]]:
        """Whether the hooks are present, current, and — when `local` — actually wired up.

        The two halves are deliberately separable. Whether the hook FILES are committed and
        current is repository state, and CI can and should check it. Whether `core.hooksPath`
        points at them is per-clone local git config that no CI checkout will ever have, so
        asserting it on a runner would fail every build for a condition that cannot hold there.

        `frameworks` is whether a local check also names a clone whose pre-commit framework hooks
        are missing (#1689). `check --quiet` turns it off, because that is how the pre-push hook
        asks, and the shims are fail-open by design: a missing framework hook prints a warning and
        lets the push through (CONTRIBUTING.md). Naming the gap must not become a refused push.
        """
        cfg = cfg or InfrastructureGhConfig.load_config()
        pin = fallback_pin or FallbackPinResolver().resolve(cfg)
        problems: list[str] = []
        target = cfg.root / Action.HOOKS_DIR

        for hook in Action.HOOKS:
            dest = target / hook
            if not dest.exists():
                problems.append(f"{Action.HOOKS_DIR}/{hook} is missing")
            elif dest.read_text(encoding="utf-8") != Action.render_hook(
                Action.TEMPLATES / hook, cfg
            ):
                problems.append(f"{Action.HOOKS_DIR}/{hook} is out of date")

        for source in Action._managed_workflows(cfg):
            dest = cfg.root / Action.WORKFLOWS_DIR / source.name
            if not dest.exists():
                problems.append(f"{Action.WORKFLOWS_DIR}/{source.name} is missing")
            else:
                existing = dest.read_text(encoding="utf-8")
                wanted = Action.render_workflow(source, cfg, fallback_pin=pin)
                if existing != wanted:
                    problem = f"{Action.WORKFLOWS_DIR}/{source.name} is out of date"
                    # Name the likeliest cause when the drift has its signature (#273). "Out
                    # of date" alone sent one diagnosis through three wrong hypotheses before
                    # a dependabot merge timestamp gave it away.
                    if Dependabot.differs_only_in_action_pins(existing, wanted):
                        problem += (
                            " — it differs ONLY in action pins, which is the signature of a bot"
                            " edit. This file is managed: its pins come from the vibey-gh"
                            " template and arrive with a vibey-gh upgrade. Re-render with"
                            " `vibey-gh install`, then ignore these actions in"
                            f" {Dependabot.DEPENDABOT_PATH} so it cannot recur"
                        )
                    problems.append(problem)

        for source, name in Action._release_assets(cfg):
            dest = cfg.root / Action.RELEASE_ASSETS_DIR / name
            if not dest.exists():
                problems.append(f"{Action.RELEASE_ASSETS_DIR}/{name} is missing")
            elif dest.read_text(encoding="utf-8") != source.read_text(encoding="utf-8"):
                problems.append(f"{Action.RELEASE_ASSETS_DIR}/{name} is out of date")

        # A present-but-unprotected dependabot config is the state that breaks managed
        # workflows on the next action release. Reported rather than rewritten: the file is
        # the adopter's, and the fix is three lines they can read.
        exposed = Dependabot.unprotected_actions(
            cfg.root, Dependabot.template_actions(Action._managed_workflows(cfg))
        )
        if exposed:
            problems.append(
                f"{Dependabot.DEPENDABOT_PATH} lets dependabot bump actions the managed"
                " workflows pin, which makes them stop matching their templates and refuses"
                " every push from the branch. Add under the github-actions ecosystem's"
                " `ignore:` — " + ", ".join(f"`dependency-name: {name}`" for name in exposed)
            )

        for line in Action.missing_union_merge_lines(cfg):
            problems.append(f"{Action.GITATTRIBUTES} is missing `{line}`")

        if local:
            import subprocess

            result = subprocess.run(
                ["git", "config", "--get", "core.hooksPath"],
                cwd=cfg.root,
                capture_output=True,
                text=True,
                check=False,
            )
            if result.stdout.strip() != Action.HOOKS_DIR:
                problems.append(f"core.hooksPath is not {Action.HOOKS_DIR} — run `vibey-gh setup`")
            problems.extend(HooksSelfSource().problems(cfg))
            if frameworks:
                problems.extend(HookInspector().problems(cfg))

        return (not problems), problems
