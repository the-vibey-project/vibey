# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import pathlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from vibey.infrastructure.gh.services.interfaces.context_sizer_interface import (
    ContextSizerInterface,
)
from vibey.infrastructure.gh.services.interfaces.review_contract_port_interface import (
    ReviewContractPortInterface,
)
from vibey.infrastructure.gh.services.interfaces.whole_review_interface import WholeReviewInterface
from vibey.infrastructure.gh.services.review_contract import ReviewContract


@dataclass(frozen=True)
class WholeReview(WholeReviewInterface):
    """The whole exact-head review, asked of a local model when no paid review is declared.

    Everything it asks comes from `contract`: the full schema the paid reviewer has always
    answered, and each documentation judgment's question. So the local model is held to the
    same review, not a local paraphrase of it. What it cannot do is see the repository --
    it sees the diff and the documents the repository declares -- and `finish` says so in
    the verdict itself, which travels further than this module.
    """

    contract: ReviewContractPortInterface = field(
        default_factory=lambda: ReviewContract.review_contract()
    )

    def schema(self) -> dict[str, object]:
        return self.contract.json_schema()

    def system_prompt(self) -> str:
        from vibey.infrastructure.gh.services.local_review import LocalReview

        items = "".join(f"- {name}: {question}\n" for name, question in self.contract.questions())
        return (
            LocalReview.VOICE_CONTRACT
            + LocalReview.WHOLE_REVIEW_INTRO
            + LocalReview.REVIEW_RULES
            + LocalReview.WHOLE_REVIEW_CONTRACT
            + items
            + LocalReview.WHOLE_REVIEW_VERDICT
        )

    def documents(self, directory: pathlib.Path, order: Sequence[str] = ()) -> dict[str, str]:
        if not directory.is_dir():
            return {}
        found: dict[str, str] = {}
        for path in sorted(directory.rglob("*")):
            # Never followed: the documents are fetched as text into this directory, and a
            # link out of it could hand the model a file from the runner itself.
            if path.is_symlink() or not path.is_file():
                continue
            name = path.relative_to(directory).as_posix()
            found[name] = path.read_text(encoding="utf-8", errors="replace")
        # In the order the repository declared them, not the order the directory lists
        # them: `trim` gives the last one way first, so the order is the priority.
        rank = {name: index for index, name in enumerate(order)}
        return dict(sorted(found.items(), key=lambda item: (rank.get(item[0], len(rank)), item[0])))

    def cut_note(self, cut: Sequence[str], dropped: Sequence[str]) -> str:
        from vibey.infrastructure.gh.services.local_review import LocalReview

        said = [f"cut short: {', '.join(cut)}"] if cut else []
        said += [f"left out entirely: {', '.join(dropped)}"] if dropped else []
        return LocalReview.DOCUMENTS_CUT_NOTE.format(what="; ".join(said)) if said else ""

    def user_prompt(
        self,
        diff: str,
        documents: Mapping[str, str],
        *,
        cut: Sequence[str] = (),
        dropped: Sequence[str] = (),
    ) -> str:
        # The diff is never cut: a whole review gates the merge alone, so it is shown the
        # whole diff or refused (`fit`). Only the optional documents give way, and the model
        # is told which -- including when every one of them was left out.
        from vibey.infrastructure.gh.services.local_review import LocalReview

        prompt = f"Review this pull request diff.\n\n<diff>\n{diff}\n</diff>"
        if documents:
            parts = [
                LocalReview.DOCUMENT_FRAME.format(name=name, text=text)
                for name, text in documents.items()
            ]
            prompt += LocalReview.DOCUMENTS_OPEN + "\n".join(parts) + LocalReview.DOCUMENTS_CLOSE
        return prompt + self.cut_note(cut, dropped)

    def trim(
        self, documents: Mapping[str, str], budget: int
    ) -> tuple[dict[str, str], list[str], list[str]]:
        from vibey.infrastructure.gh.services.local_review import LocalReview

        kept: dict[str, str] = {}
        cut: list[str] = []
        dropped: list[str] = []
        for name, text in documents.items():
            # Each document costs its frame and the newline joining it to the next.
            room = budget - len(LocalReview.DOCUMENT_FRAME.format(name=name, text="")) - 1
            if room <= 0:
                dropped.append(name)
                continue
            if len(text) > room:
                text = text[:room]
                cut.append(name)
            kept[name] = text
            budget = room - len(text)
        return kept, cut, dropped

    def fit(
        self,
        diff: str,
        documents: Mapping[str, str],
        max_document_chars: int,
        sizer: ContextSizerInterface,
    ) -> tuple[dict[str, str], list[str], list[str]]:
        # Bounded by the window and by the documents' OWN declared limit -- never by
        # `max_diff_chars`, which is the diff's. Tied to the diff's 60,000, this
        # repository's two pages already took 59,607 of it, and 394 more characters of
        # README cut docs/index.md and turned every pull request's gate red.
        # The note is counted at its longest -- every document named as both cut and left
        # out -- because which of them it names is only known after trimming.
        from vibey.infrastructure.gh.services.local_review import LocalReview

        names = list(documents)
        # Counted as SENT: sealed with check codes of the length `SIZED_CHAT` writes, so
        # documents trimmed to fit are never then refused for not fitting once sealed.
        code = "0" * (2 * LocalReview.sized_chat().code_bytes)
        sealed = LocalReview.sized_chat().seal(
            {"messages": [{"content": ""}, {"content": ""}], "format": self.schema()}, code, code
        )
        fixed = (
            len(self.system_prompt())
            + sum(len(message["content"]) for message in sealed["messages"])
            + len(json.dumps(sealed["format"]))
            + len(self.user_prompt(diff, {}))
            + len(LocalReview.DOCUMENTS_OPEN)
            + len(LocalReview.DOCUMENTS_CLOSE)
            + len(self.cut_note(names, names))
        )
        return self.trim(documents, min(max_document_chars, sizer.room_chars(fixed)))

    def finish(
        self,
        verdict: dict[str, Any],
        *,
        model: str,
        documents: Mapping[str, str],
        cut: Sequence[str] = (),
        dropped: Sequence[str] = (),
        sources: Sequence[str] = (),
        sources_cut: Sequence[str] = (),
        sources_dropped: Sequence[str] = (),
        route: str = "",
    ) -> dict[str, Any]:
        from vibey.infrastructure.gh.services.local_review import LocalReview

        shown = [f"{name} (cut to fit)" if name in cut else name for name in documents]
        left_out = (
            "; not shown, to fit the model's window: " + ", ".join(dropped) if dropped else ""
        )
        if documents:
            evidence = (
                f"this diff and the documents supplied with it ({', '.join(shown)}{left_out})"
            )
        elif dropped:
            evidence = (
                "this diff alone: every configured document was left out to fit the model's"
                f" window ({', '.join(dropped)})"
            )
        else:
            evidence = "this diff alone: none of the configured documents existed at this head"
        notice = LocalReview.WHOLE_REVIEW_NOTICE.format(evidence=evidence)
        # What it could read beside the diff as reference. Said, but never a reason to call
        # the verdict partial: the documentation contract is judged against the documents
        # alone, so only a document cut or left out makes it so.
        notice += LocalReview.source_context().evidence(sources, sources_cut, sources_dropped)
        partial = bool(cut or dropped)
        via = f" — {route}" if route else ""
        if partial:
            notice += LocalReview.WHOLE_REVIEW_PARTIAL
        verdict["summary"] = (
            f"[SOVEREIGN LANE — {model} — whole review{via}] {verdict.get('summary', '').strip()} "
            f"{notice}"
        ).strip()
        # Judged against less than the repository declared, the documentation half is not
        # an answer the gate may rely on: the verdict claims the diff half alone, and the
        # composer then refuses to read it as the whole review. The model's judgments stay
        # as it gave them -- nothing is written over them either way.
        verdict[self.contract.scope_field] = (
            [ReviewContract.DIFF_GROUNDABLE]
            if partial
            else [ReviewContract.DIFF_GROUNDABLE, ReviewContract.REQUIRES_WIDER_CONTEXT]
        )
        return verdict
