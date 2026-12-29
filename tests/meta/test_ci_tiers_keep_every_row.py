# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The CI jobs consume the plan, and no row, required check or gate goes missing (SP1-B).

A SKIPPED required check counts as passing on GitHub, so a wrong skip is silent. These tests are
the proof that the skips ci.yml now makes are the ones the diff asks for and no others:

* the PR and full tiers together are exactly today's matrices (a pinned snapshot), and the PR
  tier is a subset of the full tier, so a row is moved, never lost;
* every job-level `if:` reads only the plan's outputs, plus `uv-lock` and `lint` results and
  `cancelled()`. It never uses `always()` and never reads another job's result, so a `lint`
  failure still skips the heavy jobs and a failed, timed-out or cancelled `plan` cannot;
* the expressions are EVALUATED, by a small evaluator for the subset GitHub's expression
  language they use, with the plan's outputs absent and with its defaults: every dependant must
  run. The evaluator refuses any function or context outside that subset, so a later edit cannot
  slip a construct past it that these tests never ran;
* `gates` always runs, and the retired VS Code names are no longer required.

The evaluator is a class and the checks are module-level functions: pytest collects functions
(ADR-0016 permits it).
"""

import json
import re
import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest
import yaml

from vibey.infrastructure.gh.services.ci_areas import CiAreas

from .ci_matrix_rows import CiMatrixRows

REPO = Path(__file__).resolve().parents[2]
WORKFLOW = REPO / ".github" / "workflows" / "ci.yml"
SNAPSHOT = REPO / "tests" / "meta" / "ci_matrix_snapshot.json"
VIBEY_GH = REPO / ".vibey-gh.toml"
AREAS_TOML = REPO / ".github" / "ci-areas.toml"
MATRICES_TOML = REPO / ".github" / "ci-matrices.toml"

# Every job whose `if:` reads the plan, with the needs it has besides `plan` (what the implicit
# `success()` used to test and the `if:` now tests by name).
AREA_JOBS: dict[str, tuple[str, ...]] = {
    "noloss": ("uv-lock", "lint"),
    "postgres-compatibility": ("uv-lock", "lint"),
    "python-compatibility": ("uv-lock", "lint"),
    "linux-platform": ("uv-lock", "lint"),
    "docs": ("uv-lock", "lint"),
    "image": ("lint",),
    "image-arm64": ("lint",),
    "cluster-smoke": ("lint",),
    "chart": (),
    "installer-smoke-arch": ("lint",),
    "installer-smoke-macos": ("lint",),
    "arch-install": ("lint",),
    "client-typescript": ("lint",),
    "client-typescript-clean-machine": ("lint",),
    "client-rust": ("lint",),
    "client-rust-clean-machine": ("lint",),
    "client-c": ("lint",),
}
MATRIX_JOBS = {
    "postgres-compatibility": "postgres",
}
# `ci-result` is the one job that must run after a failure: its `always()` is the point.
ALWAYS_JOBS = {"ci-result"}
# The nightly's two guards (SP1-B Task 4), pinned in tests/meta/test_ci_nightly.py: `lint` may
# skip on a `schedule` whose tip is the last green nightly's, and `nightly-report` runs on a
# `schedule` alone.
NIGHTLY_GUARDED_JOBS = {"lint", "nightly-report"}
# The suite's two jobs read the plan for the gate level and the narrowing, not for areas; their
# `if:`s are pinned in tests/meta/test_gate_ladder.py (ADR-0120).
LADDER_JOBS = {"tests", "gates"}
# The default-OS sweeps (8.h) read the plan for the level and the shard list only, never for
# areas, so no diff skips them; pinned in tests/meta/test_ci_default_os.py.
LADDER_JOBS |= {"tests-arch", "gates-arch", "tests-macos", "gates-macos"}
PLAN_OUTPUTS = (
    "areas",
    "full",
    "tier",
    "postgres_any",
    "postgres_matrix",
)


class ExpressionError(ValueError):
    """An expression uses something the evaluator does not model."""


class ExpressionEvaluator:
    """Parses and evaluates the subset of GitHub's expression language ci.yml's `if:` uses.

    Supported: single-quoted strings, `!`, `&&`, `||`, `==`, `!=`, parentheses,
    `cancelled()`, `contains(a, b)`, `fromJSON(s)`, `needs.<job>.result`,
    `needs.plan.outputs.<name>` and `github.event_name` (the nightly's guards, SP1-B Task 4;
    an area job's `if:` may still not read it, `test_every_area_if_reads_only_...`). `&&` and `||` return an operand, as GitHub's do, and an empty
    string and `null` are falsy, `'false'` is truthy. Anything else raises `ExpressionError`:
    a function, a context or an operator outside the subset is never silently treated as true.
    """

    FUNCTIONS = ("cancelled", "contains", "fromJSON")
    _TOKEN = re.compile(
        r"""\s*(?:
            (?P<string>'(?:[^']|'')*')
          | (?P<op>&&|\|\||==|!=|!|\(|\)|,)
          | (?P<name>[A-Za-z_][A-Za-z0-9_\-]*(?:\.[A-Za-z_][A-Za-z0-9_\-]*)*)
        )""",
        re.VERBOSE,
    )

    def __init__(self, expression: str) -> None:
        self.source = expression.strip()
        self._tokens = self._tokenise(self.source)
        self._at = 0
        self.tree = self._or()
        if self._at != len(self._tokens):
            raise ExpressionError(f"unparsed tail in {expression!r}: {self._tokens[self._at :]}")

    # -- parsing ---------------------------------------------------------------------------

    @classmethod
    def _tokenise(cls, text: str) -> list[tuple[str, str]]:
        tokens: list[tuple[str, str]] = []
        at = 0
        while at < len(text):
            if text[at:].strip() == "":
                break
            match = cls._TOKEN.match(text, at)
            if match is None:
                raise ExpressionError(f"cannot tokenise {text[at:]!r} in {text!r}")
            kind = str(match.lastgroup)
            tokens.append((kind, match.group(kind)))
            at = match.end()
        return tokens

    def _peek(self) -> tuple[str, str]:
        return self._tokens[self._at] if self._at < len(self._tokens) else ("end", "")

    def _take(self, value: str | None = None) -> tuple[str, str]:
        token = self._peek()
        if value is not None and token[1] != value:
            raise ExpressionError(f"expected {value!r}, found {token[1]!r} in {self.source!r}")
        self._at += 1
        return token

    def _or(self) -> tuple[Any, ...]:
        left = self._and()
        while self._peek() == ("op", "||"):
            self._take()
            left = ("or", left, self._and())
        return left

    def _and(self) -> tuple[Any, ...]:
        left = self._eq()
        while self._peek() == ("op", "&&"):
            self._take()
            left = ("and", left, self._eq())
        return left

    def _eq(self) -> tuple[Any, ...]:
        left = self._not()
        while self._peek() in (("op", "=="), ("op", "!=")):
            operator = self._take()[1]
            left = ("eq" if operator == "==" else "ne", left, self._not())
        return left

    def _not(self) -> tuple[Any, ...]:
        if self._peek() == ("op", "!"):
            self._take()
            return ("not", self._not())
        return self._primary()

    def _primary(self) -> tuple[Any, ...]:
        kind, value = self._take()
        if kind == "string":
            return ("str", value[1:-1].replace("''", "'"))
        if (kind, value) == ("op", "("):
            inner = self._or()
            self._take(")")
            return inner
        if kind != "name":
            raise ExpressionError(f"unexpected {value!r} in {self.source!r}")
        if self._peek() == ("op", "("):
            if value not in self.FUNCTIONS:
                raise ExpressionError(f"function {value!r} is outside the evaluated subset")
            self._take("(")
            args: list[tuple[Any, ...]] = []
            if self._peek() != ("op", ")"):
                args.append(self._or())
                while self._peek() == ("op", ","):
                    self._take()
                    args.append(self._or())
            self._take(")")
            return ("call", value, tuple(args))
        parts = value.split(".")
        is_result = len(parts) == 3 and parts[0] == "needs" and parts[2] == "result"
        is_output = len(parts) == 4 and parts[:2] == ["needs", "plan"] and parts[2] == "outputs"
        is_event = value == "github.event_name"
        if not (is_result or is_output or is_event):
            raise ExpressionError(f"context {value!r} is outside the evaluated subset")
        return ("ref", value)

    # -- what it reads -----------------------------------------------------------------------

    def references(self) -> set[str]:
        found: set[str] = set()

        def walk(node: tuple[Any, ...]) -> None:
            if node[0] == "ref":
                found.add(node[1])
            elif node[0] == "call":
                found.add(f"{node[1]}()")
                for arg in node[2]:
                    walk(arg)
            elif node[0] in ("and", "or", "eq", "ne"):
                walk(node[1])
                walk(node[2])
            elif node[0] == "not":
                walk(node[1])

        walk(self.tree)
        return found

    def conjuncts(self) -> list[str]:
        """The top-level `&&` operands, as source-like text, in order."""
        terms: list[tuple[Any, ...]] = []

        def flatten(node: tuple[Any, ...]) -> None:
            if node[0] == "and":
                flatten(node[1])
                flatten(node[2])
            else:
                terms.append(node)

        flatten(self.tree)
        return [self._show(term) for term in terms]

    def _show(self, node: tuple[Any, ...]) -> str:
        kind = node[0]
        if kind == "str":
            return "'" + str(node[1]) + "'"
        if kind == "ref":
            return str(node[1])
        if kind == "call":
            return f"{node[1]}({', '.join(self._show(a) for a in node[2])})"
        if kind == "not":
            return "!" + self._show(node[1])
        symbol = {"and": "&&", "or": "||", "eq": "==", "ne": "!="}[kind]
        return f"({self._show(node[1])} {symbol} {self._show(node[2])})"

    # -- evaluation ----------------------------------------------------------------------------

    @staticmethod
    def _truthy(value: Any) -> bool:
        return value not in (None, "", 0, False)

    def evaluate(
        self,
        results: Mapping[str, str],
        outputs: Mapping[str, str],
        cancelled: bool,
        event: str = "pull_request",
    ) -> bool:
        return self._truthy(self._value(self.tree, results, outputs, cancelled, event))

    def _value(
        self,
        node: tuple[Any, ...],
        results: Mapping[str, str],
        outputs: Mapping[str, str],
        cancelled: bool,
        event: str,
    ) -> Any:
        kind = node[0]

        def go(child: tuple[Any, ...]) -> Any:
            return self._value(child, results, outputs, cancelled, event)

        if kind == "str":
            return node[1]
        if kind == "ref" and node[1] == "github.event_name":
            return event
        if kind == "ref":
            parts = str(node[1]).split(".")
            if parts[2] == "result":
                return results.get(parts[1], "")
            return outputs.get(parts[3], "")
        if kind == "not":
            return not self._truthy(go(node[1]))
        if kind == "and":
            left = go(node[1])
            return left if not self._truthy(left) else go(node[2])
        if kind == "or":
            left = go(node[1])
            return left if self._truthy(left) else go(node[2])
        if kind in ("eq", "ne"):
            same = str(go(node[1])).lower() == str(go(node[2])).lower()
            return same if kind == "eq" else not same
        name, args = node[1], [go(arg) for arg in node[2]]
        if name == "cancelled":
            return cancelled
        if name == "fromJSON":
            if args[0] == "" or args[0] is None:
                raise ExpressionError("fromJSON of an empty string: GitHub fails the expression")
            return json.loads(str(args[0]))
        needle = str(args[1]).lower()
        haystack = args[0]
        if isinstance(haystack, list):
            return any(str(item).lower() == needle for item in haystack)
        return needle in str(haystack).lower()


# ------------------------------------------------------------------------------- the workflow


def _jobs() -> dict[str, Any]:
    loaded: dict[str, Any] = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]
    return loaded


def _needs(job: str) -> list[str]:
    needs = _jobs()[job].get("needs", [])
    return [needs] if isinstance(needs, str) else list(needs)


def _if_text(job: str) -> str:
    """The job's `if:` without its `${{ }}` wrapper (a bare `!` would be a YAML tag)."""
    text = str(_jobs()[job]["if"]).strip()
    match = re.fullmatch(r"\$\{\{ (.*) \}\}", text, re.DOTALL)
    assert match, f"{job}: the `if:` must be written as ${{{{ ... }}}}"
    return match.group(1)


def _expression(job: str) -> ExpressionEvaluator:
    return ExpressionEvaluator(_if_text(job))


def _default_outputs() -> dict[str, str]:
    """The plan's outputs when its `cli` step never ran: what its first step writes."""
    steps = _jobs()["plan"]["steps"]
    script = str(steps[0]["run"])
    written: dict[str, str] = {}
    for line in script.splitlines():
        match = re.match(r"^\s*(?:echo\s+)?\"?([a-z_]+)=(.*?)\"?\s*$", line)
        if match and match.group(1) in PLAN_OUTPUTS:
            written[match.group(1)] = match.group(2)
    return written


def _runs(job: str, outputs: Mapping[str, str], **results: str) -> bool:
    every = {"uv-lock": "success", "lint": "success", "plan": "success", **results}
    return _expression(job).evaluate(every, outputs, cancelled=False)


def _outputs_for(
    paths: list[str], event: str = "pull_request", base_ref: str = "develop"
) -> dict[str, str]:
    areas = CiAreas.load(REPO / ".github" / "ci-areas.toml", REPO / ".github" / "ci-matrices.toml")
    return areas.outputs(areas.classify(paths, event=event, base_ref=base_ref))


def _would_run(outputs: Mapping[str, str]) -> set[str]:
    return {job for job in AREA_JOBS if _runs(job, outputs)}


# ------------------------------------------------------------------------------- the evaluator


def test_the_evaluator_models_github_semantics() -> None:
    def run(text: str, **outputs: str) -> bool:
        return ExpressionEvaluator(text).evaluate({"lint": "success"}, outputs, cancelled=False)

    assert run("needs.plan.outputs.full != 'false'") is True  # absent
    assert run("needs.plan.outputs.full != 'false'", full="false") is False
    assert run("needs.plan.outputs.full != 'false'", full="true") is True
    assert run("needs.lint.result == 'SUCCESS'") is True  # comparison ignores case
    assert run("!cancelled() && needs.lint.result == 'success'") is True
    assert (
        run(
            "contains(fromJSON(needs.plan.outputs.areas || '[]'), 'docs')",
            areas='["docs"]',
        )
        is True
    )
    assert run("contains(fromJSON(needs.plan.outputs.areas || '[]'), 'docs')") is False
    assert ExpressionEvaluator("!cancelled()").evaluate({}, {}, cancelled=True) is False
    with pytest.raises(ExpressionError, match="empty string"):
        run("contains(fromJSON(needs.plan.outputs.areas), 'docs')")


@pytest.mark.parametrize(
    "text",
    [
        "always()",
        "success()",
        "failure()",
        "format('{0}', needs.plan.outputs.full)",
        "startsWith(needs.plan.outputs.full, 't')",
        "github.ref == 'refs/heads/develop'",
        "github.event.before == 'x'",
        "needs.gates.outputs.full == 'true'",
        "needs.plan.outputs == 'x'",
        "needs.plan.result == 'success' && toJSON(needs)",
        "needs.plan.outputs.full != 'false' <= 3",
    ],
)
def test_the_evaluator_rejects_anything_outside_the_subset(text: str) -> None:
    with pytest.raises(ExpressionError):
        ExpressionEvaluator(text)


# ------------------------------------------------------------------------------- the matrices


def _snapshot() -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    return loaded


def _canonical(rows: list[dict[str, Any]]) -> list[str]:
    return sorted(json.dumps(row, sort_keys=True) for row in rows)


@pytest.mark.parametrize("job", sorted(MATRIX_JOBS))
def test_the_union_of_the_pr_and_full_rows_is_the_snapshot(job: str) -> None:
    union = CiMatrixRows.full(job) + [
        row for row in CiMatrixRows.pr(job) if row not in CiMatrixRows.full(job)
    ]
    assert _canonical(union) == _canonical(_snapshot()[job]), (
        f"{job}: the PR and full tiers no longer add up to the matrix ci.yml declared before "
        "the plan job (tests/meta/ci_matrix_snapshot.json). A row was dropped or invented."
    )


@pytest.mark.parametrize("job", sorted(MATRIX_JOBS))
def test_every_pr_row_is_a_full_row(job: str) -> None:
    full = CiMatrixRows.full(job)
    assert [row for row in CiMatrixRows.pr(job) if row not in full] == []


@pytest.mark.parametrize("job", sorted(MATRIX_JOBS))
def test_the_job_reads_its_matrix_from_the_plan(job: str) -> None:
    output = MATRIX_JOBS[job]
    strategy = _jobs()[job]["strategy"]
    reads = f"fromJSON(needs.plan.outputs.{output}_matrix"
    # A plan that dies before its first step leaves the output empty and `fromJSON('')`
    # fails the job: fall back to the full literal, the one the defaults step writes.
    literal = json.dumps({"include": CiMatrixRows.full(job)}, separators=(",", ":"))
    assert strategy["matrix"] == f"${{{{ {reads} || '{literal}') }}}}"
    assert strategy["fail-fast"] is False


def test_the_default_matrices_are_the_full_tier_as_literals() -> None:
    defaults = _default_outputs()
    for job, output in MATRIX_JOBS.items():
        literal = json.loads(defaults[f"{output}_matrix"])
        assert literal == {"include": CiMatrixRows.full(job)}, job
        assert defaults[f"{output}_any"] == "true", job
        # The plan job falls through from the CLI to those literals.
        outputs = _jobs()["plan"]["outputs"]
        want = f"${{{{ steps.cli.outputs.{output}_matrix || steps.defaults.outputs.{output}_matrix }}}}"
        assert outputs[f"{output}_matrix"] == want


def test_the_default_matrix_literals_are_what_the_cli_prints_for_the_full_tier() -> None:
    printed = {
        job: json.dumps({"include": CiMatrixRows.full(job)}, separators=(",", ":"))
        for job in MATRIX_JOBS
    }
    defaults = _default_outputs()
    for job, output in MATRIX_JOBS.items():
        assert defaults[f"{output}_matrix"] == printed[job], (
            f"{job}: the literal in the plan job's first step differs from "
            f"`vibey-gh ci-matrix --job {job} --tier full`; regenerate it from the CLI"
        )


# ------------------------------------------------------------------------------- the `if:`s


def test_exactly_the_area_jobs_have_an_if_and_the_always_jobs_keep_theirs() -> None:
    with_if = {job for job, spec in _jobs().items() if "if" in spec}
    expected = set(AREA_JOBS) | ALWAYS_JOBS | NIGHTLY_GUARDED_JOBS | LADDER_JOBS
    assert with_if == expected, sorted(with_if ^ expected)
    assert _jobs()["ci-result"]["if"] == "always()"


@pytest.mark.parametrize("job", sorted(AREA_JOBS))
def test_every_area_if_reads_only_the_plan_outputs_and_the_two_gating_results(job: str) -> None:
    allowed = {"cancelled()", "contains()", "fromJSON()"}
    for reference in _expression(job).references():
        if reference in allowed:
            continue
        assert reference.startswith("needs.plan.outputs.") or reference in (
            "needs.uv-lock.result",
            "needs.lint.result",
        ), f"{job}: its `if:` reads {reference}"


@pytest.mark.parametrize("job", sorted(AREA_JOBS))
def test_no_if_uses_always_or_reads_another_jobs_result(job: str) -> None:
    text = _if_text(job)
    assert "always(" not in text
    assert "needs.plan.result" not in text
    assert "needs.gates" not in text
    assert "success()" not in text


@pytest.mark.parametrize("job", sorted(AREA_JOBS))
def test_every_job_with_an_if_has_plan_in_its_needs(job: str) -> None:
    assert "plan" in _needs(job)
    assert set(_needs(job)) - {"plan"} == set(AREA_JOBS[job]), (
        f"{job}: its other needs changed; `!cancelled()` replaces the implicit `success()`, "
        "so every one of them must be named in the `if:`"
    )


@pytest.mark.parametrize("job", sorted(AREA_JOBS))
def test_the_if_replaces_the_implicit_success_without_losing_the_chain(job: str) -> None:
    terms = _expression(job).conjuncts()
    assert terms[0] == "!cancelled()", f"{job}: {terms}"
    tested = {
        term for term in terms if term.endswith(".result == 'success')") or "result ==" in term
    }
    assert tested == {f"(needs.{need}.result == 'success')" for need in AREA_JOBS[job]}, (
        f"{job}: a failed uv-lock or lint must still skip it ({terms})"
    )
    area = terms[len(AREA_JOBS[job]) + 1 :]
    assert area, f"{job}: no area clause"
    if job in MATRIX_JOBS:
        # The `<job>_any` output IS the area test of a matrix job: the CLI folds the areas and
        # `select_on` into it and
        # it is the guard that keeps an empty matrix away from `strategy`.
        guard = f"(needs.plan.outputs.{MATRIX_JOBS[job]}_any != 'false')"
        assert guard in area, f"{job}: the `_any` guard is missing ({area})"
    else:
        assert any("needs.plan.outputs.full" in term for term in area), (
            f"{job}: `full` must be tested before the areas"
        )


@pytest.mark.parametrize("job", sorted(AREA_JOBS))
def test_the_full_test_comes_before_any_areas_parse_and_fromjson_is_guarded(job: str) -> None:
    text = _if_text(job)
    if "fromJSON" in text:
        assert "fromJSON(needs.plan.outputs.areas || '[]')" in text
        assert text.index("needs.plan.outputs.full") < text.index("fromJSON")
        assert text.count("fromJSON(") == text.count("fromJSON(needs.plan.outputs.areas || '[]')")


@pytest.mark.parametrize("job", sorted(AREA_JOBS))
def test_with_the_plan_outputs_absent_every_dependant_runs(job: str) -> None:
    assert _runs(job, {}), f"{job} must fail open when the plan wrote nothing"


@pytest.mark.parametrize("job", sorted(AREA_JOBS))
def test_with_the_default_outputs_every_dependant_runs(job: str) -> None:
    defaults = _default_outputs()
    assert defaults["full"] == "true"
    assert _runs(job, defaults)
    # ... and whatever the plan's own result was: nothing reads it.
    for result in ("success", "failure", "cancelled", "skipped"):
        assert _runs(job, defaults, plan=result), f"{job} with needs.plan.result={result}"


@pytest.mark.parametrize("job", sorted(AREA_JOBS))
def test_a_partial_plan_still_fails_open(job: str) -> None:
    # The CLI printed some keys and not others (a crash mid-write).
    for keep in ("full", "areas", "postgres_any"):
        partial = {keep: _default_outputs()[keep]}
        assert _runs(job, partial), f"{job} with only {keep!r}"


@pytest.mark.parametrize("job", sorted(AREA_JOBS))
def test_a_failed_uv_lock_or_lint_or_a_cancellation_still_skips(job: str) -> None:
    for need in AREA_JOBS[job]:
        assert not _runs(job, {}, **{need: "failure"}), f"{job} must skip when {need} failed"
        assert not _runs(job, {}, **{need: "skipped"}), f"{job} must skip when {need} was skipped"
        assert not _runs(job, {}, **{need: "cancelled"})
    assert not _expression(job).evaluate({}, {}, cancelled=True)


# ------------------------------------------------------------------------------- the areas


def test_gates_is_never_skipped_by_the_plan() -> None:
    # It reads the plan's outputs, so it waits for it, but only `uv-lock`, `lint` and a
    # cancellation may skip it: a failed or skipped plan leaves it running on the defaults.
    assert "plan" in _needs("gates")
    assert "needs.plan.outputs" not in _if_text("gates")
    assert "needs.plan.result" not in _if_text("gates")


# --- the truth table: a job runs when, and only when, ci-areas.toml says its area changed --------


def _declared() -> dict[str, Any]:
    loaded: dict[str, Any] = tomllib.loads(AREAS_TOML.read_text(encoding="utf-8"))
    return loaded


def _sample_paths() -> list[str]:
    """One concrete path per glob of every declared area (`**` becomes a file name)."""
    paths: list[str] = []
    for spec in _declared()["areas"].values():
        for glob in spec["paths"]:
            paths.append(glob.replace("**", "sample.txt"))
    return sorted(set(paths))


def test_every_area_job_is_declared_in_the_area_map_and_the_other_way_round() -> None:
    declared = _declared()["jobs"]
    assert set(declared) == set(AREA_JOBS)
    areas = set(_declared()["areas"])
    for job, names in declared.items():
        assert names and set(names) <= areas, f"{job}: {names} names an undeclared area"


def test_a_matrix_jobs_declared_areas_are_what_the_matrix_map_selects_on() -> None:
    matrices = tomllib.loads(MATRICES_TOML.read_text(encoding="utf-8"))
    for job in MATRIX_JOBS:
        spec = matrices[job]
        want = set(spec.get("areas", ())) | set(spec.get("select_on", ()))
        assert set(_declared()["jobs"][job]) == want, job


@pytest.mark.parametrize("path", _sample_paths())
def test_every_job_runs_when_and_only_when_a_declared_area_of_it_changed(path: str) -> None:
    outputs = _outputs_for([path])
    changed = set(json.loads(outputs["areas"]))
    full = outputs["full"] == "true"
    expected = (
        set(AREA_JOBS)
        if full
        else {job for job, names in _declared()["jobs"].items() if changed & set(names)}
    )
    assert _would_run(outputs) == expected, (
        f"{path}: areas {sorted(changed)}, full={full}; the workflow's `if:`s disagree with "
        "the [jobs] table of .github/ci-areas.toml"
    )


@pytest.mark.parametrize("pair", [("python", "docs"), ("python", "deploy")])
def test_the_union_of_two_areas_runs_the_union_of_their_jobs(pair: tuple[str, str]) -> None:
    samples = {area: _declared()["areas"][area]["paths"][0].replace("**", "s.txt") for area in pair}
    outputs = _outputs_for(list(samples.values()))
    changed = set(json.loads(outputs["areas"]))
    expected = {job for job, names in _declared()["jobs"].items() if changed & set(names)}
    assert _would_run(outputs) == expected


@pytest.mark.parametrize(
    "path",
    [
        "src/vibey/infrastructure/gh/advisories.py",
        "src/vibey/domain/qwenloop/x.py",
        "src/vibey/infrastructure/skills/x.py",
        "src/vibey/capabilities/runners/x.py",
    ],
)
def test_a_change_inside_a_former_tenants_context_is_an_ordinary_python_change(path: str) -> None:
    # There is one package (ADR-0115): the contexts that were tenants are not areas of their
    # own, and no per-tenant job exists, so their sources run the python jobs like any other.
    outputs = _outputs_for([path])
    assert outputs["full"] == "false"
    assert json.loads(outputs["areas"]) == ["python"]
    assert {"noloss", "postgres-compatibility"} <= _would_run(outputs)


def test_a_deploy_only_diff_runs_the_postgres_matrix() -> None:
    # tests/infrastructure/db/test_keda_scaler_query.py reads deploy/helm/golden.
    outputs = _outputs_for(["deploy/helm/vibey/values.yaml"])
    assert "postgres-compatibility" in _would_run(outputs)


def test_the_dockerfiles_copied_files_exist() -> None:
    # A docs-only diff skips `image`, so a deleted or renamed README.md (COPY'd, and the
    # pyproject `readme`) is caught here, by the root gates that run on every diff.
    lines = (REPO / "deploy/docker/Dockerfile").read_text(encoding="utf-8").splitlines()
    missing = []
    for line in lines:
        words = line.split()
        if not words or words[0] != "COPY" or any(w.startswith("--from") for w in words):
            continue
        for source in [w for w in words[1:-1] if not w.startswith("--")]:
            if not (REPO / source).exists():
                missing.append(source)
    assert missing == []
    assert (REPO / "README.md").is_file()


def test_a_docs_only_diff_skips_the_heavy_jobs() -> None:
    outputs = _outputs_for(["docs/guides/getting-started.md"])
    assert outputs["full"] == "false"
    # `docs` is the strict site build, the one job that exists to check exactly this diff.
    assert _would_run(outputs) == {"docs"}
    assert outputs["postgres_any"] == "false"


def test_a_python_only_diff_runs_the_python_jobs_and_the_image() -> None:
    outputs = _outputs_for(["src/vibey/domain/x.py"])
    assert outputs["full"] == "false"
    assert _would_run(outputs) == {
        "noloss",
        "postgres-compatibility",
        "python-compatibility",
        "linux-platform",
        "image",
        "image-arm64",
        "cluster-smoke",
        "chart",
        "installer-smoke-arch",
        "installer-smoke-macos",
        "arch-install",
        # python can change the hub contract the clients are generated from (ADR-0142).
        "client-typescript",
        "client-typescript-clean-machine",
        "client-rust",
        "client-rust-clean-machine",
        "client-c",
    }
    assert [row["postgres"] for row in json.loads(outputs["postgres_matrix"])["include"]] == [
        14,
        18,
    ]


def test_a_ci_workflow_diff_runs_everything() -> None:
    outputs = _outputs_for([".github/workflows/ci.yml"])
    assert outputs["full"] == "true"
    assert _would_run(outputs) == set(AREA_JOBS)


@pytest.mark.parametrize("event", ["merge_group", "workflow_dispatch", "schedule"])
def test_the_full_events_run_everything(event: str) -> None:
    outputs = _outputs_for(["docs/x.md"], event=event, base_ref="")
    assert _would_run(outputs) == set(AREA_JOBS)


def test_a_pull_request_into_main_runs_everything() -> None:
    outputs = _outputs_for(["docs/x.md"], base_ref="main")
    assert _would_run(outputs) == set(AREA_JOBS)


# ------------------------------------------------------------------------------- VS Code


def _required_checks() -> dict[str, list[str]]:
    config = tomllib.loads(VIBEY_GH.read_text(encoding="utf-8"))
    return {
        name: list(spec["required_checks"])
        for name, spec in config["rulesets"].items()
        # `[rulesets.forgejo]` is the per-rule Forgejo declaration (ADR-0096), not a ruleset.
        if isinstance(spec, dict) and name != "forgejo"
    }


def test_no_ruleset_requires_a_retired_vscode_job() -> None:
    # The extension is retired (ADR-0108): a required check no job produces would block every
    # merge, so neither ruleset may name one and ci.yml must not carry the jobs.
    assert not [name for name in _jobs() if name.startswith("vscode-extension")]
    for ruleset, names in _required_checks().items():
        assert not [n for n in names if n.startswith("VS Code extension")], ruleset


def test_the_required_names_that_ci_produces_are_plain_job_names() -> None:
    jobs = _jobs()
    ci_names = {spec["name"]: job for job, spec in jobs.items() if "name" in spec}
    for ruleset, names in _required_checks().items():
        for name in names:
            if name == "gates":
                # Named by level (ADR-0120): exactly `gates` wherever a ruleset asks for it. An
                # unexpanded template matches no required check, which blocks rather than passes.
                assert jobs["gates"]["name"].endswith("|| 'gates' }}")
            elif name in ci_names:
                assert "${{" not in name
                assert "strategy" not in jobs[ci_names[name]], (
                    f"{ruleset}: {name!r} is produced by a matrix job, whose skipped name is "
                    "the unexpanded template"
                )


def test_the_repository_still_declares_a_plan_that_never_fails_a_dependant() -> None:
    plan = _jobs()["plan"]
    assert plan["continue-on-error"] is True
    assert "needs" not in plan
    assert "if" not in plan
