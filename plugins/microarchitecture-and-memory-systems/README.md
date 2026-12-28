# CPU, GPU, NPU and Memory Microarchitecture

Explains how processors and memory actually run code, and why speed so rarely matches the simple model.

**Use it when** you are chasing performance or need to know what the hardware really does. It is a reference to look things up in, not a course.

```text
/plugin install microarchitecture-and-memory-systems@vibey
```

## Skills

The reference is split into 6 skills, so a task loads only the part it needs.

- **uarch-pipelining-out-of-order-branch-prediction-and-simd** (§0–§5): architecture versus microarchitecture (the chip's internal design), pipelining, out-of-order execution, branch prediction, and SIMD execution units.
- **uarch-caches-coherence-consistency-and-virtual-memory** (§6–§10): cache organization, coherence, memory consistency models, virtual memory and address translation, and prefetching.
- **uarch-gpu-npu-dataflow-and-numeric-formats** (§11–§14): GPU design and memory systems, neural processors (NPUs) and dataflow architectures, and numeric formats.
- **uarch-dram-memory-controllers-power-and-security** (§15–§19): DRAM internals, memory controllers, emerging memory interfaces, power and clocking, and microarchitectural security.
- **uarch-isa-simulation-measurement-roofline-and-specialization** (§20–§24): instruction set (ISA) design, simulation and modelling, measuring performance honestly, the roofline model and fundamental limits, and specialization.
- **uarch-reference** (§25–§30): what is changing now, misconceptions, numbers, books, a quick reference and the method.

## How to read it

- **Section numbers are shared by all 6 skills.** A pointer written §N → `skill` means section N, in that skill.
- **Sections stand alone.** Read only the one you need.
- **Every claim is tagged by how long it will hold.** It is a stable fundamental, a detail tied to a version, or a contested question.
- **Checked in August 2026.** A snapshot lists what will go out of date first.
