# Web Browser Development

Helps you build web browsers, or reason about how they work.

**Use it when** you have a question about rendering, networking, security or web standards. It is a reference to look things up in. It does not teach the subject from the start.

```text
/plugin install web-browser-development@vibey
```

## Skills

The reference is split into 5 skills, so a task loads only the part it needs.

- **browser-engine-architecture-and-networking** (§0–§3): the browser engines that exist, the multi-process model with sandboxing, and networking.
- **browser-rendering-pipeline** (§4–§7): turning HTML into the page's object model (DOM), styles, layout, paint and compositing, and how JavaScript and the event loop fit in.
- **browser-security-and-privacy** (§8–§9): security from the same-origin policy to site isolation and Spectre defenses, plus privacy and anti-tracking.
- **browser-extensions-platform-and-standards** (§10–§14): extensions, storage, media and device features, accessibility, standards and interoperability, testing, telemetry and shipping.
- **browser-development-reference** (§15–§20): anti-patterns, contested questions, what is current, key works, a quick reference, and sources and method.

The source also covers the economics and governance of engine development.

## How to read it

- **Section numbers are shared by all 5 skills.** `§N → skill` means section N, in that skill.
- **Sections stand alone.** Read only the one you need.
- **Every claim is tagged by how long it will hold.** It is a stable fundamental, a detail tied to a version, or a contested question.
- **Checked in August 2026.** A currency snapshot lists what will go out of date first.
