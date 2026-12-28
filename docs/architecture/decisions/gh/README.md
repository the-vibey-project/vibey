# Architecture decision records

These records explain why `vibey-gh` works the way it does. Each one covers a decision with
lasting consequences. It gives the context, the options, the decision, the security impact, the migration and the
consequences.

| ADR | Decision | Status |
|---|---|---|
| [0001](0001-forge-neutral-nouns.md) | The forge-neutral nouns | proposed |
| [0002](0002-forgejo-is-the-sovereign-default-forge.md) | Forgejo is the sovereign default forge | proposed |
| [0003](0003-one-graphql-walk-in-the-transport.md) | One GraphQL walk in the `vibey-gh` transport, shared by every capability that reads GitHub's GraphQL API | proposed |
| [0004](0004-the-wiki-is-a-mirror-inside-the-snapshot.md) | The wiki is captured as a mirror of its own git repository inside the snapshot, and verified with it | proposed |
| [0005](0005-fitting-the-duration-dilation-phi-and-emitting-the-repair-gradient.md) | Fitting the duration dilation φ and emitting the repair gradient | accepted on merge |
| [0006](0006-rendering-the-managed-workflow-set-per-forge.md) | Rendering the managed workflow set per forge | proposed |
| [0007](0007-the-delivery-forecast-is-published-from-the-operators-machine.md) | The delivery forecast is published from the operator's machine | accepted on merge |

**What the statuses mean**

- **Proposed**: the record needs operator ratification.
- **Accepted on merge**: the operator has ruled, and ratifies the record by merging it.

To add a record, use the next number in sequence and a short title, such as
`0001-decision-title.md`.
