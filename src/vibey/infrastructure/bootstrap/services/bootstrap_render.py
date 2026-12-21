# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from html import escape
from typing import TYPE_CHECKING, Any

from vibey.infrastructure.bootstrap.services.interfaces.bootstrap_render_interface import (
    BootstrapRenderInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.models.alert_record import AlertRecord


class BootstrapRender(BootstrapRenderInterface):
    """HTML rendering for alert emails and digest fragments."""

    _REDACT_KEYS: set[str] = {
        "password",
        "secret",
        "token",
        "authorization",
        "client_secret",
        "api_key",
        "apikey",
        "connection_string",
    }

    @staticmethod
    def _redact(ctx: dict[str, Any]) -> dict[str, Any]:
        """Shallow-copy redactor — any key whose lowercase form contains a
        substring from ``_REDACT_KEYS`` has its value replaced with ``***``."""
        out: dict[str, Any] = {}
        for key, value in ctx.items():
            if (
                isinstance(key, str)
                and any(s in key.lower() for s in BootstrapRender._REDACT_KEYS)
                and value
            ):
                out[key] = "***"
            else:
                out[key] = value
        return out

    @staticmethod
    def _row(label: str, value: str) -> str:
        return (
            f'<tr><td style="padding:4px 8px;border:1px solid #ddd;font-weight:bold;">{escape(label)}</td>'
            f'<td style="padding:4px 8px;border:1px solid #ddd;">{escape(value)}</td></tr>'
        )

    @staticmethod
    def _render_alert_html(rec: AlertRecord) -> str:
        """Render a single alert as a self-contained HTML table."""
        redacted = BootstrapRender._redact(rec.context)
        rows = [
            BootstrapRender._row("Severity", rec.severity.value.upper()),
            BootstrapRender._row("Subject", rec.subject),
            BootstrapRender._row("Dedup key", rec.dedup_key),
            BootstrapRender._row("Occurrences", str(rec.count)),
        ]
        for key, value in redacted.items():
            rows.append(BootstrapRender._row(key, str(value)))
        return (
            '<html><body style="font-family:Helvetica,Arial,sans-serif;color:#333;">'
            f"<h2 style='margin-bottom:0;'>{escape(rec.subject)}</h2>"
            f"<p style='color:#888;margin-top:4px;'>Severity: <b>{escape(rec.severity.value.upper())}</b></p>"
            '<table style="border-collapse:collapse;border:1px solid #ddd;">'
            + "".join(rows)
            + "</table>"
            '<p style="font-size:11px;color:#888;margin-top:16px;">'
            "This alert is rate-limited and deduped. Sustained occurrences will be escalated."
            "</p></body></html>"
        )

    @staticmethod
    def _render_alert_row(r: AlertRecord) -> str:
        """Render one row of a digest table (5 columns)."""
        ctx_html = "<br/>".join(
            f"{escape(str(k))}: {escape(str(v))}"
            for k, v in BootstrapRender._redact(r.context).items()
        )
        return (
            "<tr>"
            f'<td style="padding:4px 8px;border:1px solid #ddd;">{escape(r.severity.value.upper())}</td>'
            f'<td style="padding:4px 8px;border:1px solid #ddd;">{r.count}</td>'
            f'<td style="padding:4px 8px;border:1px solid #ddd;">{escape(r.subject)}</td>'
            f'<td style="padding:4px 8px;border:1px solid #ddd;">{escape(r.dedup_key)}</td>'
            f'<td style="padding:4px 8px;border:1px solid #ddd;">{ctx_html}</td>'
            "</tr>"
        )

    @staticmethod
    def render_pending_alerts_html(records: list[AlertRecord]) -> str:
        """Render the pending-alerts digest fragment for inclusion in a daily email."""
        if not records:
            return ""
        rows = "".join(BootstrapRender._render_alert_row(r) for r in records)
        return (
            "<h3>Batched alerts since last digest</h3>"
            '<table style="border-collapse:collapse;border:1px solid #ddd;width:100%;">'
            "<thead><tr>"
            '<th style="padding:4px 8px;border:1px solid #ddd;">Severity</th>'
            '<th style="padding:4px 8px;border:1px solid #ddd;">Count</th>'
            '<th style="padding:4px 8px;border:1px solid #ddd;">Subject</th>'
            '<th style="padding:4px 8px;border:1px solid #ddd;">Dedup key</th>'
            '<th style="padding:4px 8px;border:1px solid #ddd;">Context</th>'
            "</tr></thead><tbody>" + rows + "</tbody></table>"
        )
