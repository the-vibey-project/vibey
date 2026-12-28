# Design Patterns

Helps you choose a design pattern, and notice when you should use none.

**Use it when** you are shaping or reviewing a software design. Overusing patterns is the main way this goes wrong, so the reference gives that the most weight. It is not a tutorial.

```text
/plugin install design-patterns@vibey
```

## Skills

The reference is split into 5 skills, so a task loads only the part it needs.

- **patterns-foundations-gof-and-alternatives** (§0–§5): what a pattern is, and an honest critique of the Gang of Four (GoF) book. It audits which of the 23 patterns survive in modern languages. It also covers functional and data-oriented alternatives, and dependency injection.
- **patterns-architectural** (§6–§7): architectures from layered through hexagonal and domain-driven design (DDD) to microservices, plus monoliths and modules.
- **patterns-distributed-concurrency-and-messaging** (§8–§11): distributed data, resilience, concurrency, integration and messaging patterns.
- **patterns-llm-agentic-and-legacy-migration** (§12–§13): the emerging patterns for LLM and agent systems, and patterns for migrating legacy code.
- **patterns-reference** (§14–§20): anti-patterns with a table, contested questions, what is changing, key works, a quick reference, sources and method.

## How to read it

- **Section numbers are shared by all 5 skills.** `§N → skill` means section N, in that skill.
- **Sections stand alone.** Read only the one you need.
- **Every claim is tagged by how long it will hold.** It is a stable fundamental, a detail tied to a version, or a contested question.
- **Checked in August 2026.** A snapshot lists what will go out of date first.
