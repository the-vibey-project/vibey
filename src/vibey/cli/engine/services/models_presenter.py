# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json

from vibey.cli.engine.models.models_report import ModelsReport
from vibey.cli.engine.services.interfaces.models_presenter_interface import ModelsPresenterInterface


class ModelsPresenter(ModelsPresenterInterface):
    def lines(self, report: ModelsReport) -> list[str]:
        lines = ["Model families (a starting tag for each; fetch it with the command shown):"]
        for family in report.families:
            lines.append(f"  {family.label:<15} {family.suggested_tag:<22} {family.pull}")
        lines += ["", f"Installed in the Ollama at {report.ollama_url}:"]
        if report.problem is not None:
            lines.append(f"  {report.problem}")
            return lines
        if not report.installed:
            lines.append("  no models yet")
        for model in report.installed:
            belongs = model.family or "outside the families above"
            lines.append(f"  {model.tag}  ({belongs}, {model.size_gb:.1f} GB)")
            if model.capabilities is None:
                lines.append("      this Ollama does not say what it can do: unknown")
                continue
            lines.append(f"      Ollama reports: {', '.join(model.capabilities) or 'nothing'}")
            lines += [f"      can be tried for: {job}" for job in model.jobs]
        lines += ["", "`vibey models --json` has the same facts for a program."]
        return lines

    def json(self, report: ModelsReport) -> str:
        from vibey.cli.engine.services.models import Models

        return json.dumps(
            {
                "families": [Models.vars_of(f) for f in report.families],
                "ollama_url": report.ollama_url,
                "problem": report.problem,
                "installed": [
                    {
                        "tag": m.tag,
                        "family": m.family,
                        "size_gb": m.size_gb,
                        "capabilities": None if m.capabilities is None else list(m.capabilities),
                        "jobs": list(m.jobs),
                    }
                    for m in report.installed
                ],
            },
            indent=2,
        )
