# Flight Software

Explains what makes software for spacecraft different, and how to build and test it.

**Use it when** you design, review or study software that flies. It is a reference to look things up in. It does not teach the subject from the start.

```text
/plugin install flight-software@vibey
```

## Skills

The reference is split into 5 skills, so a task loads only the part it needs.

- **flightsw-architecture-languages-and-standards** (§0–§3): routing, what makes flight software different, architecture and the frameworks worth knowing, and languages and coding standards, including Rust's real status.
- **flightsw-processors-radiation-and-real-time** (§4–§7): flight processors, radiation effects in software terms, real-time discipline, and choosing a real-time operating system (RTOS).
- **flightsw-fdir-time-telemetry-and-updates** (§8–§11): fault detection, isolation and recovery (FDIR), time and clocks, command and telemetry, data handling, and updates in flight.
- **flightsw-gnc-verification-ground-and-autonomy** (§12–§16): guidance, navigation and control (GNC) software, verification and validation, the ground segment, onboard autonomy and AI, and the failures that produced the rules.
- **flightsw-reference** (§17–§20): what is current and contested, books and standards, a quick reference, and the method.

## How to read it

- **Section numbers are shared by all 5 skills.** `§N → skill` means section N, in that skill.
- **Sections stand alone.** Read only the one you need.
- **Every claim is tagged by how long it will hold.** It is a stable fundamental, a detail tied to a version, or a contested question.
- **Checked in August 2026.** A snapshot flags what will go out of date first.
