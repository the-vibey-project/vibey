# Embedded Systems & IoT Controls

A deep technical reference for connected devices and control systems, from the chip to the cloud.

**Use it when** you are writing firmware, wiring up industrial control or bringing up a new board. It is a reference to look things up in, not a tutorial.

```text
/plugin install embedded-iot-controls@vibey
```

## Skills

The reference is split into 5 skills, so a task loads only the part it needs.

- **embedded-silicon-and-firmware-models** (§0–§2): sorting out what kind of problem you have, then silicon, memory, peripherals and firmware programming models. These include bare metal, an RTOS (real-time operating system) and embedded Linux.
- **embedded-languages-realtime-and-patterns** (§3–§5): the languages and concurrency models that hold up under real-time limits, timing correctness, and the everyday firmware design patterns.
- **embedded-industrial-control-connectivity-and-cloud** (§6–§9): industrial control and operational technology (OT), control theory as firmware uses it, connectivity from BLE to cellular and MQTT, and managing device fleets in the cloud.
- **embedded-security-safety-and-testing** (§10–§13): device security and regulation, functional safety standards, testing and debugging, and board bring-up.
- **embedded-reference** (§14–§19): contested questions with both cases, who and what to cite, the failures every embedded engineer should know, what is changing, quick reference cards, sources and method.

## How to read it

- **Section numbers are shared by all 5 skills.** `§N → skill` means section N, in that skill.
- **Sections stand alone.** Read only the one you need.
- **Every claim is tagged by how long it will hold.** It is a stable fundamental, a detail tied to a version, or a contested question.
- **Checked in August 2026.** A snapshot lists what will go out of date first.
