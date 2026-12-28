# Cryptocurrency and Blockchain Development

Helps you engineer blockchain systems at both layers: the chain itself and the applications on it.

**Use it when** you work on a blockchain protocol or write smart contracts. It is a reference to look things up in. It does not teach the subject from the start.

```text
/plugin install cryptocurrency-development@vibey
```

## Before you rely on it

This is an engineering document, not investment advice.

## Skills

The reference is split into 4 skills, so a task loads only the part it needs.

- **blockchain-protocol-layer** (§0–§3 and §11–§12): routing and the protocol layer.
  - Nodes: consensus and execution clients, state and storage, and node operation.
  - Change and scale: hard forks and the EIP (upgrade proposal) process, layer 2 and rollups, building a chain, and cross-chain.
- **blockchain-smart-contract-development** (§4–§8): the EVM (Ethereum Virtual Machine) and gas, Solidity and Vyper, contract architecture with proxies and upgrades, token standards, oracles, DeFi primitives, MEV, and account abstraction.
- **blockchain-security-testing-and-ops** (§9–§10 and §13):
  - Testing with Foundry and Hardhat, fuzzing and formal verification.
  - Security and auditing.
  - Deployment, key management, indexing and frontend integration, and operations.
- **blockchain-reference** (§14–§19): anti-patterns, contested questions, what is current, the key works, a quick reference, and sources and method.

## How to read it

- **Section numbers are shared by all 4 skills.** `§N → skill` means section N, in that skill.
- **Sections stand alone.** Read only the one you need.
- **Every claim is tagged by how long it will hold.** It is a stable fundamental, a detail tied to a version, or a contested question.
- **Checked in August 2026.** A snapshot flags what will go out of date first.
