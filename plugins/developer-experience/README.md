# Developer Experience

Helps you make a codebase, command line, API, documentation, interface or AI-agent surface pleasant and predictable to use. This is developer experience, often written DevEx or DX.

**Use it when** you are designing or reviewing something developers or non-developers will use. It is a reference to look things up in, not a course.

```text
/plugin install developer-experience@vibey
```

## Skills

The source is one blueprint in two parts: the developer's experience, then device-specific interfaces and paths for non-developers. It is split into 9 skills, so a task loads only the part it needs.

- **devex-principles-and-feedback-loops**: the ten graded rules, how far to trust each source, short feedback loops, one-command setup, and a `doctor` check command.
- **devex-cli-and-errors**: rules for command-line interfaces, and the eight-part shape of a good error message.
- **devex-api-sdk-and-docs**: API and SDK design (method placement, defaults, time to first call, versioning). Also documentation: Diataxis, the README's first screen and executable docs.
- **devex-interfaces-onboarding-and-agents**: keyboard-first and accessible tools, barriers for newcomers, and AI agents (AGENTS.md, llms.txt, MCP budgets).
- **devex-surface-placement**: the eight rules for deciding which device or surface gets each feature, and where each capability lives first.
- **devex-editor-and-desktop-surfaces**: VS Code extensions and desktop apps. It covers using native surfaces first, webview and notification rules, activation and disposables, and the native-feel checklist.
- **devex-mobile-and-web-surfaces**: iOS, Android and web apps. It covers what a phone is for in a developer product, widget quality tiers, installable web apps (PWAs), and identity versus interaction.
- **devex-non-developers-and-visual-design**: a path for non-developers (template, run, change, reveal, export) and private by default. Also design tokens, WCAG 2.2 AA and the European Accessibility Act.
- **devex-reference**: measurement (what people perceive and what the workflow shows), the launch checklist, every contested claim, and the sources. Part 2's unverified claims are included.

## How to read it

- **Every rule has an evidence grade.** A is peer-reviewed or a large study, B is a credible practitioner or single study, and C is vendor or opinion.
- **Weak evidence is flagged, not smoothed over.** One section says which claims to hold loosely.
- **The blueprint is dated Oct 23, 2026.** The evidence base and the claims about AI tooling age fastest.
