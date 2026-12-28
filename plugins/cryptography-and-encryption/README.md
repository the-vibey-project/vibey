# Cryptography and Encryption

Helps you choose cryptography and use it correctly. It starts from what cryptography does and does not solve.

**Use it when** you have to pick an algorithm or protocol, or check how one is used. It is a reference to look things up in. It does not teach the subject from the start.

```text
/plugin install cryptography-and-encryption@vibey
```

## Skills

The reference is split into 6 skills, so a task loads only the part it needs.

- **crypto-what-it-solves-threat-models-randomness-hashes-and-macs** (§0–§5): routing, what cryptography does and does not solve, threat models, randomness, hash functions, and message authentication codes (MACs).
- **crypto-symmetric-aead-public-key-and-signatures** (§6–§10): symmetric encryption, authenticated encryption (AEAD), public key cryptography, key exchange and forward secrecy, and digital signatures.
- **crypto-passwords-tls-pki-messaging-and-disk-encryption** (§11–§16): password storage and key derivation functions (KDFs), TLS, certificates and PKI, end-to-end encrypted messaging, disk and file encryption, and other protocols.
- **crypto-implementation-failures-key-management-and-agility** (§17–§19): the implementation mistakes that break sound designs, key management, and crypto agility (being able to swap algorithms).
- **crypto-advanced-constructions-blockchain-and-policy** (§20–§22): advanced constructions, blockchain cryptography, and law and policy.
- **crypto-reference** (§23–§28): what is live, misconceptions, key numbers, books and references, a quick reference, and the method.

## How to read it

- **Section numbers are shared by all 6 skills.** `§N → skill` means section N, in that skill.
- **Sections stand alone.** Read only the one you need.
- **Every claim is tagged by how long it will hold.** It is a stable fundamental, a detail tied to a version, or a contested question.
- **Checked in August 2026.** A snapshot flags what will go out of date first.
