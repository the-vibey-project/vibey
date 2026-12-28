# Assembly Programming

Helps you write and read assembly language, and decide when it is the wrong tool.

**Use it when** you write assembly or inline assembly, tune hot code, or read disassembly. It is a reference to look things up in. It does not teach the subject from the start.

```text
/plugin install assembly-programming@vibey
```

## Skills

The reference is split into 4 skills, so a task loads only the part it needs.

- **assembly-fundamentals-and-isas** (§0–§5): routing, when to use assembly, and the machine model. Then the main instruction sets (ISAs): x86-64, AArch64 (ARM64), RISC-V, and others including embedded and historical ones.
- **assembly-toolchain-performance-and-simd** (§6–§10): calling conventions and ABIs, assembler syntax and toolchains, reading disassembly, performance on out-of-order superscalar hardware, and SIMD and vector programming.
- **assembly-systems-crypto-and-inline** (§11–§14): systems assembly, cryptographic and constant-time assembly, inline assembly and intrinsics, and debugging, testing and verification.
- **assembly-reference** (§15–§20): anti-patterns, contested questions, what is current, the key works, a quick reference, and sources and method.

## How to read it

- **Section numbers are shared by all 4 skills.** `§N → skill` means section N, in that skill.
- **Sections stand alone.** Read only the one you need.
- **Every claim is tagged by how long it will hold.** It is a stable fundamental, a detail tied to a version, or a contested question.
- **Checked in August 2026.** A snapshot flags what will go out of date first.
