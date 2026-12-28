# ARM: A Deep Dive

Explains ARM from the licensing business behind its processor families to porting real software onto it.

**Use it when** you design for, port to or tune software on ARM. It is a reference to look things up in. It does not teach the subject from the start.

```text
/plugin install arm-architecture-deep-dive@vibey
```

## Skills

The reference is split into 6 skills, so a task loads only the part it needs.

- **arm-what-arm-is-licensing-families-and-isa-generations** (§0–§4): routing, what "ARM" actually names, the licensing model, product families, and the generations of the instruction set architecture (ISA).
- **arm-aarch64-exception-levels-memory-model-and-mmu** (§5–§9): AArch64 registers and instruction design, exception levels, the weak memory model, and address translation (the MMU).
- **arm-vectors-atomics-numerics-and-security-architecture** (§10–§15):
  - Computing: vector extensions, atomics and synchronization, floating point and numerics.
  - Security: TrustZone, pointer authentication, BTI, MTE, and CCA and Realms.
- **arm-system-architecture-boot-and-virtualization** (§16–§20): big.LITTLE and DynamIQ, interrupts and timers (including GIC), interconnect (including AMBA), boot and firmware, and virtualization.
- **arm-cortex-m-toolchain-porting-and-performance** (§21–§25): Cortex-M and embedded, toolchains and ABIs (binary interfaces), porting from x86, performance analysis, and the competition.
- **arm-reference** (§26–§31): what is live, misconceptions, key numbers, sources, a quick reference, and the method.

## How to read it

- **Section numbers are shared by all 6 skills.** `§N → skill` means section N, in that skill.
- **Sections stand alone.** Read only the one you need.
- **Every claim is tagged by how long it will hold.** It is a stable fundamental, a detail tied to a version, or a contested question.
- **Checked in August 2026.** A snapshot flags what will go out of date first.
