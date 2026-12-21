# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Example 44 — db + outbox + ACS email."""

from __future__ import annotations

# Requires: pip install 'vibey[bootstrap-all]'
# Env: DATABASE_URL, ACS_CONNECTION_STRING, ACS_SENDER_ADDRESS
from vibey.infrastructure.bootstrap.repositories.db import Db
from vibey.infrastructure.bootstrap.repositories.outbox import Outbox
from vibey.infrastructure.bootstrap.services.acs_email_sender import AcsEmailSender


def main() -> None:
    Session = Db.get_sessionmaker()
    sender = AcsEmailSender()
    with Session() as session:
        outbox = Outbox(session)
        outbox.enqueue(
            idempotency_key="digest-2026-06-29",
            payload={
                "to_recipients": ["ops@example.com"],
                "subject": "Weekly digest",
                "html_body": "<p>Hello</p>",
            },
        )
        session.commit()
        sent = Outbox.drain_outbox(session, sender)
        session.commit()
        print(f"drained {sent} message(s)")


if __name__ == "__main__":
    main()
