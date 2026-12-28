# Theory of Computation

Theory of computation as working knowledge for software engineers: what can be computed, what cannot, and what to do about hard problems.

**Use it when** you meet a parser, a slow regex or a problem that may be NP-hard. It is a reference to look things up in, not a course.

```text
/plugin install theory-of-computation@vibey
```

## Skills

The reference is split into 5 skills, so a task loads only the part it needs.

- **toc-automata-regex-and-parsing** (§0–§3): automata and the Chomsky hierarchy as a design tool. Also regular expressions and their catastrophic slowdown attack (ReDoS), and parsing and grammar classes.
- **toc-computability-and-complexity** (§4–§7): what you cannot compute, complexity classes and recognising NP-completeness, what to do when your problem is NP-hard, and SAT and SMT solvers.
- **toc-beyond-np-space-and-distributed-limits** (§8–§11): beyond NP, fine-grained complexity, space complexity and streaming, and the impossibility results for distributed computing.
- **toc-type-systems-and-randomization** (§12–§13): type systems, logic and verification (including Curry-Howard), and randomness, approximation and heuristics.
- **toc-reference** (§14–§19): anti-patterns, contested questions, a currency snapshot, the core reading, a quick reference, and sources and method.

## How to read it

- **Section numbers are shared by all 5 skills.** A pointer written §N → `skill` means section N, in that skill.
- **Sections stand alone.** Read only the one you need.
- **Every claim is tagged by how long it will hold.** It is a stable fundamental, a detail tied to a version, or a contested question.
- **Checked in August 2026.** A snapshot lists what will go out of date first.
