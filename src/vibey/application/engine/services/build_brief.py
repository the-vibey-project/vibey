# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Final

from vibey.application.engine.services.interfaces.build_brief_interface import BuildBriefInterface
from vibey.domain.engine.models.acceptance_criterion import AcceptanceCriterion
from vibey.domain.engine.services.design_spec import DesignSpec


class BuildBrief(BuildBriefInterface):
    """What a BUILD job tells the engine about the work, besides its title.

    A real run of a local 20B model spent twenty sessions on one item without producing anything
    usable, and its logs show why: the whole prompt was the item's id and title, generic house
    rules and the verification commands. The objective, the constraints (several of them name the
    very files to reuse), the item's own acceptance criteria and the files it is meant to write were
    nowhere in what it was handed. The only other source was `.vibey/context/`, which the model
    had to find, and which in a worktree is whatever was last *committed* there: the accepted spec
    is published to the checkout's working tree, a worktree is cut from a commit, and in that run
    the folder held an earlier, unrelated job's spec (host routing in `next.config.ts`), so the
    model went looking for the wrong thing in the wrong file.

    So the prompt carries the brief itself, rendered here from the accepted spec and the work
    item's own payload: pure text, no I/O. An item planned before the payload carried these
    fields, or a project with no accepted spec, renders only what it has; with neither, nothing,
    and the prompt is what it always was.
    """

    MAX_BRIEF_CHARS: Final = 14_000

    """A brief past this is cut at a line, with a note. A local model's window is the scarce thing;
the spec's rules and this item's criteria come first, so a cut loses the least."""

    _TRUNCATED: Final = (
        "\n(the rest of this brief was cut for length; AGENTS.md and the files above remain)\n"
    )

    @staticmethod
    def render_work_item_brief(spec: DesignSpec | None, payload: Mapping[str, object]) -> str:
        """The brief for one work item, or "" when there is nothing to say."""
        sections = [
            *BuildBrief._what_is_being_built(spec),
            *BuildBrief._rules(spec),
            *BuildBrief._this_item(spec, payload),
            *BuildBrief._also_required(payload),
            *BuildBrief._how_to_work(spec, payload),
        ]
        if not sections:
            return ""
        brief = "# Your task\n\n" + "\n\n".join(sections) + "\n"
        if len(brief) <= BuildBrief.MAX_BRIEF_CHARS:
            return brief
        cut = brief[: BuildBrief.MAX_BRIEF_CHARS].rsplit("\n", 1)[0]
        return cut + "\n" + BuildBrief._TRUNCATED

    @staticmethod
    def _what_is_being_built(spec: DesignSpec | None) -> list[str]:
        if spec is None:
            return []
        parts = [f"## What is being built\n\n{spec.objective.strip()}"]
        if spec.walking_skeleton.strip():
            parts.append(
                f"The first slice proves the primary path end to end: {spec.walking_skeleton.strip()}"
            )
        return ["\n\n".join(parts)]

    @staticmethod
    def _rules(spec: DesignSpec | None) -> list[str]:
        if spec is None:
            return []
        sections = []
        if spec.constraints:
            lines = "\n".join(
                f"- [{'must' if constraint.kind.value == 'hard' else 'prefer'}] {constraint.text.strip()}"
                for constraint in spec.constraints
            )
            sections.append(f"## Rules for all of this work (from the accepted spec)\n\n{lines}")
        if spec.non_goals:
            lines = "\n".join(f"- {goal.strip()}" for goal in spec.non_goals)
            sections.append(f"## Out of scope\n\n{lines}")
        return sections

    @staticmethod
    def _this_item(spec: DesignSpec | None, payload: Mapping[str, object]) -> list[str]:
        title = str(payload.get("title", "")).strip()
        claimed = BuildBrief._strings(payload.get("acceptance_ids"))
        files = BuildBrief._strings(payload.get("files_touched_hint"))
        built_on = BuildBrief._strings(payload.get("depends_on_items"))
        if not (claimed or files or built_on):
            return []
        parts = [f"## Your work item: {title}" if title else "## Your work item"]
        if claimed:
            known = (
                {criterion.criterion_id: criterion for criterion in spec.criteria} if spec else {}
            )
            lines = [
                BuildBrief._criterion_line(known.get(criterion_id), criterion_id)
                for criterion_id in claimed
            ]
            parts.append("Make these acceptance criteria true:\n" + "\n".join(lines))
        if files:
            paths = "\n".join(f"- {path}" for path in files)
            parts.append(
                "Files you are expected to create or change (a guess made while planning: where the "
                "repository already has a place for one, change that file or put the new one "
                f"beside its kind instead):\n{paths}"
            )
        if built_on:
            parts.append(
                "Earlier work items are already merged into your branch, so their code is here: "
                + ", ".join(built_on)
                + "."
            )
        return ["\n\n".join(parts)]

    @staticmethod
    def _also_required(payload: Mapping[str, object]) -> list[str]:
        notes = BuildBrief._strings(payload.get("notes"))
        if not notes:
            return []
        return ["## Also required\n\n" + "\n".join(f"- {note}" for note in notes)]

    @staticmethod
    def _criterion_line(criterion: AcceptanceCriterion | None, criterion_id: str) -> str:
        if criterion is None:
            return f"- {criterion_id} (not found in the accepted spec)"
        return (
            f"- {criterion.criterion_id}: given {criterion.given.strip()}, when {criterion.when.strip()}, "
            f"then {criterion.then.strip()}. Measured by: {criterion.fit.strip()}"
        )

    @staticmethod
    def _how_to_work(spec: DesignSpec | None, payload: Mapping[str, object]) -> list[str]:
        if spec is None and not BuildBrief._strings(payload.get("acceptance_ids")):
            return []
        return [
            "## How to work\n\n"
            "1. Read AGENTS.md first: it holds the repository's own conventions.\n"
            "2. Read the files above that already exist. Then find the closest thing this "
            "repository already has to what you are building (list the directory beside each "
            "file you will write and its sibling directories) and read it: copy its structure, "
            "its imports and its test style rather than inventing your own.\n"
            "3. Import and call only what exists. Before you use a function, component or module "
            "from another file, open that file or search for its export and use the name it "
            "really has; if what you need does not exist, create it in a file listed above. "
            "Use the framework the repository uses, not one you know from elsewhere.\n"
            "4. Everything you need to know about the task is in this brief. `.vibey/context/` in "
            "this repository may describe earlier, unrelated work: do not follow it where it "
            "disagrees with this brief.\n"
            "5. Run the verification commands below and fix what they report; do not weaken them. "
            "If you are stuck, say exactly what is missing in plain text and stop calling tools: "
            "do not write placeholder files or repeat commands that already ran."
        ]

    @staticmethod
    def _strings(value: object) -> Sequence[str]:
        if not isinstance(value, list | tuple):
            return ()
        return tuple(str(item).strip() for item in value if str(item).strip())
