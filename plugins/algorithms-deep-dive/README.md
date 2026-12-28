# Algorithms Deep Dive

Helps you choose algorithms and data structures and reason about them. It covers why textbook speed estimates can mislead on a real machine, and how to measure instead of guessing.

**Use it when** you are a working software engineer weighing real trade-offs. It is a reference to look things up in. It does not teach the subject from the start.

```text
/plugin install algorithms-deep-dive@vibey
```

## Skills

The reference is split into 5 skills, so a task loads only the part it needs.

- **algo-foundations-and-machine-model** (§0–§2): routing, how to choose, and the machine you are actually programming, which is what makes asymptotic analysis lie.
- **algo-data-structures** (§3–§6): arrays and sequences, hash tables, trees and ordered structures, and heaps and priority queues.
- **algo-core-algorithms** (§7–§11): sorting and searching as libraries really implement them, and indexing. Also graphs, strings and text, dynamic programming, greedy methods and amortization.
- **algo-probabilistic-concurrency-and-measurement** (§12–§14): probabilistic and streaming structures, vector and similarity search, concurrent data structures, and the measurement discipline that separates real optimization from folklore.
- **algo-reference** (§15–§20): anti-patterns, contested questions, what is current, the key works, a quick reference, and sources and method.

## How to read it

- **Section numbers are shared by all 5 skills.** `§N → skill` means section N, in that skill.
- **Sections stand alone.** Read only the one you need.
- **Every claim is tagged by how long it will hold.** It is a stable fundamental, a detail tied to a version, or a contested question.
- **Checked in August 2026.** A snapshot flags what will go out of date first.
