# Automotive Software

Explains how vehicle software is built in practice, and why it differs from other software.

**Use it when** you work on, or with, software that runs in cars. It is a reference to look things up in, not a course.

```text
/plugin install automotive-software@vibey
```

## Skills

The reference is split into 5 skills, so a task loads only the part it needs.

- **auto-architecture-buses-and-autosar** (§0–§4): what makes the field different, and E/E (electrical and electronic) architecture, including the move to zonal and central compute. It covers the CAN and Automotive Ethernet networks, and AUTOSAR Classic and Adaptive.
- **auto-real-time-safety-and-cybersecurity** (§5–§7): real-time scheduling, and functional safety under ISO 26262, including ASIL decomposition and SOTIF. It also covers cybersecurity under ISO/SAE 21434 and the UN regulations that gate market access.
- **auto-diagnostics-ota-and-adas** (§8–§10): diagnostics, flashing and over-the-air (OTA) updates, and driver assistance and autonomy (ADAS), including the validation problem.
- **auto-process-testing-domains-and-supply-chain** (§11–§14): process and toolchain, testing, the vehicle software domains, and how the supply chain really works.
- **auto-reference** (§15–§20): anti-patterns, key numbers, what actually moved, books and resources, a quick reference and the method.

## How to read it

- **Section numbers are shared by all 5 skills.** A pointer written §N → `skill` means section N, in that skill.
- **Sections stand alone.** Read only the one you need.
- **Every claim is tagged by how long it will hold.** It is a stable fundamental, a detail tied to a version, or a contested question.
- **Checked in August 2026.** A snapshot lists what will go out of date first.
