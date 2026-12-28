# OS Development: Linux Kernel and Shell

Helps you work on Linux from inside the kernel up to shell scripts, including the traps that can destroy someone's data.

**Use it when** you are writing kernel code, tracing a system problem or writing shell scripts. It is a deep technical reference, not a course.

```text
/plugin install os-development-kernel-shell@vibey
```

## Skills

The reference is split into 5 skills, so a task loads only the part it needs.

- **linux-kernel-architecture-and-code** (§0–§3): kernel architecture, writing kernel code in C and Rust, module and driver development, and concurrency.
  - Architecture covers processes, scheduling, memory, the virtual file system (VFS), block, networking, interrupts and locking.
- **linux-syscalls-ebpf-boot-and-init** (§4–§7): system calls and the userspace ABI, eBPF and sched_ext, and boot, init, cgroups and containers.
- **linux-shell-scripting-and-userland** (§8–§11): the shell semantics that cause the bugs, choosing a shell, defensive scripting and the userland tools. Shells covered run from POSIX sh through bash, zsh, fish and nushell.
- **linux-kernel-debugging-process-and-hardening** (§12–§14): debugging and tracing, the kernel development process, and security hardening.
- **linux-kernel-shell-reference** (§15–§20): anti-patterns, contested questions, a currency snapshot, the core reading, a quick reference, and sources and method.

## How to read it

- **Section numbers are shared by all 5 skills.** A pointer written §N → `skill` means section N, in that skill.
- **Sections stand alone.** Read only the one you need.
- **Every claim is tagged by how long it will hold.** It is a stable fundamental, a detail tied to a version, or a contested question.
- **Checked in August 2026.** A snapshot lists what will go out of date first.
