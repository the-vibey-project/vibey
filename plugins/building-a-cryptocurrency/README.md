# Building a Cryptocurrency

Helps you design and ship your own blockchain, from the cryptographic primitives up. There is enough detail to build one in the style of Bitcoin, Ethereum or Monero.

**Use it when** you are building the chain itself, not an app on an existing chain.

```text
/plugin install building-a-cryptocurrency@vibey
```

## Before you rely on it

This is an **engineering reference, not investment advice**. Creating a cryptocurrency is a legitimate software engineering exercise, with well-documented open-source reference implementations.

Deploying one that handles real value carries serious legal, financial and security responsibilities. **Consult counsel** about securities law, AML/KYC requirements and consumer protection in your jurisdiction. Do this before launching anything that distributes tokens to the public. The skills repeat this wherever they touch issuance, distribution or sale.

## The idea everything builds on

> A cryptocurrency is a **replicated state machine** with **Sybil-resistant leader election** and a
> **fork-choice rule**, producing eventual (or explicit) agreement on an ordered log of transactions.
> Everything else — the token, the wallets, the smart contracts, the governance — is built on top of
> that foundation.

In plain words, many computers keep the same record and agree on the order of entries. Fake identities must not be able to take control.

Every major chain is a variation on one of **three reference architectures**:

- Bitcoin's UTXO ledger, which tracks unspent transaction outputs;
- Ethereum's account-and-code model;
- Monero's privacy-enhanced UTXOs.

They differ on ledger model, consensus, finality, programmability and privacy. Knowing how lets you choose on purpose instead of by imitation.

## Skills

The reference is split into 8 skills, so a task loads only the part it needs.

- **coin-what-it-is-and-the-three-architectures** (§1): the definition, the Bitcoin, Ethereum and Monero comparison, and the five design decisions that follow.
- **coin-cryptographic-primitives** (§2): hashes and the length-extension attack, and ECDSA, Schnorr and Ed25519 signatures with the nonce hazard. Also Merkle trees and tries, HD wallets and key management.
- **coin-consensus-and-finality** (§3): proof of work, proof of stake, Sybil resistance, fork choice, and what finality actually promises.
- **coin-building-a-utxo-chain** (§4): the UTXO model, script, validation, and what forking Bitcoin involves.
- **coin-building-an-account-chain** (§5): the account and world-state model, the Ethereum Virtual Machine (EVM), gas, and shipping smart contracts.
- **coin-privacy-features** (§6): ring signatures, stealth addresses, confidential amounts and zero-knowledge approaches.
- **coin-networking-and-tokenomics** (§7–§8): peer-to-peer gossip and block propagation, then issuance, fees, supply and incentive design.
- **coin-security-and-the-build-guide** (§9–§10): what actually loses money, and an ordered guide to building and launching.

## How to read it

- **Section numbers are shared by all 8 skills.** A reference written as `§N → skill` points into that sibling skill.

## Related plugins

Three plugins cover this ground from different directions:

- **`building-a-cryptocurrency`** (this one): you are building **the chain itself**.
- **`cryptocurrency-development`**: you are building **on** an existing chain.
  - Contracts: Solidity and Vyper, architecture and upgradeability, ERC standards.
  - DeFi primitives and MEV.
  - Practice: Foundry and Hardhat, fuzzing, formal verification, deployment and key management.
- **`money-on-the-internet`**: you are **using** a payment rail, or accepting payment on one. It compares Bitcoin, Ethereum, Monero, PayPal and Stripe on finality, censorship, programmability, privacy and cost.

Also nearby: `cryptography-and-encryption` covers the primitives as a discipline. `quantum-cryptography-and-quantum-internet` covers the post-quantum question.
