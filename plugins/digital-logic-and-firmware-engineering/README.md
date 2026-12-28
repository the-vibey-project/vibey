# CMOS, Logic Gates and Firmware Engineering

Explains digital hardware from the transistor up to the firmware that boots it, as two layers of one stack.

**Use it when** you are working on chips, logic design or firmware and need to check how a layer behaves. It is a reference, not a course.

```text
/plugin install digital-logic-and-firmware-engineering@vibey
```

## Skills

The reference is split into 5 skills, so a task loads only the part it needs.

- **logic-devices-transistors-cmos-gates-and-power** (§0–§8): the hardware layer and the firmware layer, then the devices.
  - Diodes, transistors as switches and MOSFET switching behaviour.
  - Static CMOS gates, sizing and drive strength, and other logic families.
  - Where the power in CMOS actually goes.
- **logic-standard-cells-boolean-minimization-and-arithmetic** (§9–§13): standard cells, Boolean algebra, minimization, combinational building blocks and arithmetic circuits.
- **logic-sequential-timing-metastability-cdc-and-hdl** (§14–§19): latches and flip-flops, timing and metastability, state machines, clock domain crossing (CDC), hardware description languages (HDL) and synthesis, test and design for test (DFT).
- **logic-firmware-boot-root-of-trust-embedded-practice-and-security** (§20–§25): the firmware landscape, the boot sequence, root of trust and verified boot, ACPI and platform interfaces, embedded practice and firmware security.
- **logic-reference** (§26–§31): what is changing now, misconceptions, key numbers, sources, a quick reference and the method.

## How to read it

- **Section numbers are shared by all 5 skills.** `§N → skill` means section N, in that skill.
- **Sections stand alone.** Read only the one you need.
- **Every claim is tagged by how long it will hold.** It is a stable fundamental, a detail tied to a version, or a contested question.
- **Checked in August 2026.** A snapshot lists what will go out of date first.
