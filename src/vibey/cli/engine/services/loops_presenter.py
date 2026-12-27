# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json

from vibey.application.engine.contracts.effort_run import EffortRun
from vibey.application.engine.contracts.loop_engine import LoopEngine
from vibey.application.engine.contracts.loop_view import LoopView
from vibey.application.engine.contracts.loops_report import LoopsReport
from vibey.cli.engine.services.interfaces.loops_presenter_interface import LoopsPresenterInterface
from vibey.domain.engine.services.engine_affordances import EngineAffordances
from vibey.domain.engine.services.engine_descriptor import EngineDescriptor


class LoopsPresenter(LoopsPresenterInterface):
    """Renders the loops as a small table per loop for a person, or as JSON for a program."""

    def lines(self, report: LoopsReport) -> list[str]:
        lines: list[str] = []
        for view in report.loops:
            lines += [*self._loop_lines(view, report), ""]
        lines.append(
            f"Canon 8.b names {report.paid_default_engine.value} the paid default; the "
            "selector does not apply it yet, and rotates paid engines by weight. "
            "`vibey loops --json` has every engine's full facts."
        )
        return lines

    def json(self, report: LoopsReport) -> str:
        return json.dumps(self._document(report), indent=2)

    def _loop_lines(self, view: LoopView, report: LoopsReport) -> list[str]:
        standing = (
            "the default loop: the Claude Code CLI; a local engine runs only while its switch is on"
            if view.default
            else "declared only by canon 8.b; the selector does not read a paid declaration "
            "yet, and picks a paid engine whenever no local engine is eligible"
        )
        lines = [f"{view.loop.value} (tier {view.tier.value}): {standing}"]
        if not view.engines:
            return [*lines, "  no engines"]
        rows = [
            ["", *(engine.descriptor.engine_id.value for engine in view.engines)],
            ["switched on", *("yes" if engine.enabled else "no" for engine in view.engines)],
            [
                "$ per Mtok in/out",
                *(
                    f"{e.descriptor.cost_per_mtok_in:.2f}/{e.descriptor.cost_per_mtok_out:.2f}"
                    for e in view.engines
                ),
            ],
            ["model", *(engine.default_model or "-" for engine in view.engines)],
            *(
                [effort.name, *(self._cell(engine.efforts[index]) for engine in view.engines)]
                for index, effort in enumerate(report.efforts)
            ),
        ]
        widths = [max(len(row[column]) for row in rows) for column in range(len(rows[0]))]
        lines += [
            "  " + "  ".join(cell.ljust(width) for cell, width in zip(row, widths, strict=True))
            for row in rows
        ]
        lines = [line.rstrip() for line in lines]
        for engine in view.engines:
            name = engine.descriptor.engine_id.value
            if engine.switch is not None and engine.on_by_default:
                lines.append(
                    f"  {name} is off unless switched on by {engine.switch}=1, or by its key "
                    "under [features] in vibey.toml"
                )
            elif engine.switch is not None:
                lines.append(
                    f"  {name} is switched on by {engine.switch}=1, or by its key under "
                    "[features] in vibey.toml"
                )
            lines.append(self._capability_line(name, engine.descriptor.affordances))
            lines += [f"  note on {name}: {note}" for note in engine.notes]
        return lines

    @staticmethod
    def _cell(run: EffortRun) -> str:
        """What one effort passes, its flags without their dashes, and what it really
        achieves when that is not what was asked."""
        passed = " ".join(token.removeprefix("--") for token in run.argv) or "(no flags)"
        return passed if run.achieved == run.effort else f"{passed} -> {run.achieved.name}"

    def _document(self, report: LoopsReport) -> dict[str, object]:
        return {
            "efforts": [effort.name for effort in report.efforts],
            "default_loop": report.default_loop.value,
            "paid_default_engine": report.paid_default_engine.value,
            "paid_default": report.paid_default_engine.value,
            "ladder": {
                "phase_base": {
                    phase.name: effort.name for phase, effort in report.ladder.phase_base.items()
                },
                "build_attempts": [effort.name for effort in report.ladder.build_attempts],
                "exhausted_after": report.ladder.exhausted_after,
                "rotates_when_effort_rises": report.ladder.rotates_when_effort_rises,
            },
            "loops": [self._loop(view) for view in report.loops],
        }

    def _loop(self, view: LoopView) -> dict[str, object]:
        return {
            "loop": view.loop.value,
            "tier": view.tier.value,
            "default": view.default,
            "declared_only": view.declared_only,
            "engines": [self._engine(engine) for engine in view.engines],
            "by_effort": {
                effort.name: [
                    {
                        "engine_id": choice.engine_id.value,
                        "model": choice.model,
                        "achieved": choice.achieved.name,
                    }
                    for choice in choices
                ]
                for effort, choices in view.by_effort.items()
            },
        }

    def _engine(self, engine: LoopEngine) -> dict[str, object]:
        descriptor = engine.descriptor
        return {
            "engine_id": descriptor.engine_id.value,
            "binary": descriptor.binary,
            "state_dir": descriptor.state_dir,
            "enabled": engine.enabled,
            "switch": engine.switch,
            "on_by_default": engine.on_by_default,
            "repealed": engine.repealed,
            "cost_per_mtok_in": descriptor.cost_per_mtok_in,
            "cost_per_mtok_out": descriptor.cost_per_mtok_out,
            "default_model": engine.default_model,
            "efforts": [
                {
                    "effort": run.effort.name,
                    "argv": list(run.argv),
                    "achieved": run.achieved.name,
                    "model": run.model,
                    "notes": run.notes,
                }
                for run in engine.efforts
            ],
            "capabilities": self._capabilities(descriptor.affordances),
            "done_marker": descriptor.done_marker,
            "plan_flag": descriptor.plan_flag,
            "supports_cwd_flag": descriptor.supports_cwd_flag,
            "base_weight": descriptor.base_weight,
            "run": list(engine.run),
            "controls": self._controls(descriptor),
            "events": {
                "path": descriptor.events.path,
                "envelope": (
                    descriptor.events.envelope.value
                    if descriptor.events.envelope is not None
                    else None
                ),
            },
            # Names only, as declared: the command never reads a variable's value.
            "env": {
                "auth": list(descriptor.auth_env),
                "passthrough": list(descriptor.env_passthrough),
            },
            "notes": list(engine.notes),
        }

    @staticmethod
    def _capabilities(affordances: EngineAffordances) -> dict[str, object]:
        return {
            "images": affordances.images,
            "files": affordances.files,
            "paste_text": affordances.paste_text,
            "paste_images": affordances.paste_images,
            "plugins": affordances.plugins.value if affordances.plugins is not None else None,
            "mcp": affordances.mcp,
            "skills": affordances.skills,
            "web_search": affordances.web_search,
            "evidence": dict(affordances.evidence),
        }

    @classmethod
    def _capability_line(cls, name: str, affordances: EngineAffordances) -> str:
        """Every capability the engine is shown to have, shown not to have, and not known to
        have, in the document's key order; a group with nothing in it is left out."""
        groups: dict[str, list[str]] = {"yes": [], "no": [], "unknown": []}
        for key, value in cls._capabilities(affordances).items():
            if key == "evidence":
                continue
            if value is None:
                groups["unknown"].append(key)
            elif value is False:
                groups["no"].append(key)
            else:
                groups["yes"].append(key if value is True else f"{key} ({value})")
        said = "; ".join(f"{group} {', '.join(keys)}" for group, keys in groups.items() if keys)
        return f"  {name} capabilities: {said}"

    @staticmethod
    def _controls(descriptor: EngineDescriptor) -> dict[str, object]:
        controls = descriptor.controls
        return {
            verb: list(argv) if argv is not None else None
            for verb, argv in (
                ("stop", controls.stop),
                ("wind_down", controls.wind_down),
                ("prompt", controls.prompt),
            )
        }
