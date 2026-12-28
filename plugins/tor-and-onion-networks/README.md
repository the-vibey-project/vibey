# Tor and Onion Networks

Explains how the Tor anonymity network works, how it is run, and how to build on it.

**Use it when** you are assessing what Tor protects, writing software that uses it, or running a relay, bridge or onion service. It is a reference to look things up in, not a course.

```text
/plugin install tor-and-onion-networks@vibey
```

## Before you rely on it

**Nothing here routes around the law.** Relays, bridges and onion services are legal in most jurisdictions, and abused in the same way roads are. The operations skill carries the abuse, notice and exit-operator obligations alongside the configuration.

## Skills

The reference is split into 8 skills, so a task loads only the part it needs.

- **tor-protocol-circuits-and-cell-cryptography** (§1–§5): what Tor is and does not promise, and its history.
  - Circuits: cells, channels, the telescoping handshake, and where the TLS ends.
  - Cryptography: TAP, ntor and ntor-v3, and the migration from tor1 to CGO cell encryption.
  - Flow: SENDME, congestion control and Conflux.
- **tor-network-consensus-guards-and-paths** (§6–§7): the network as something operated, and path selection.
  - Relays and flags, the nine directory authorities, the hourly consensus and bandwidth weights.
  - How users are counted, and reading the network with Relay Search, Onionoo, ExoneraTor and CollecTor.
  - Why guards exist, guard pinning, path restrictions and "happy families".
- **tor-onion-services-and-hardening** (§8–§9): version 3 onion services end to end.
  - The address is the key; publishing and blinded descriptors; introduction and rendezvous points; what changed from v2.
  - Hardening: guard discovery and vanguards, proof-of-work defence, Onionbalance, Onionspray and EOTK, and Onion-Location and Alt-Svc discovery.
- **tor-censorship-circumvention-and-bridges** (§10): the censorship arms race.
  - Fingerprinting versus enumeration, and the obfs4, Snowflake, WebTunnel, meek and Conjure transports.
  - How bridges are handed out, the 2026 Snowflake DTLS war, and Iran's 2025 stealth blackout.
- **tor-attack-literature-and-threat-model** (§11): the attacks, ordered by what actually unmasks people.
  - End-to-end confirmation as a design limit, and why no website-fingerprinting defence ships by default.
  - Guard discovery, Sybil and malicious relays, exit content attacks, directory harvesting, denial of service and client-side unmasking.
- **tor-ecosystem-alternatives-and-governance** (§12, §14–§16): the 2026 software ecosystem.
  - C tor versus Arti, end-user platforms, and tools for operators and developers.
  - Tor against I2P, mixnets and VPNs; governance and funding; specs, proposals and foundational papers.
- **tor-building-on-tor-software-patterns** (§13.1–§13.4, §13.6, handbook §1): building on Tor in code.
  - The five patterns, `socks5h` and stream isolation, and the control port.
  - Onion services: ephemeral ones, and long-lived ones in `torrc` with client authorization v3.
  - Onion-Location and Alt-Svc, torsocks and its limits, embedding Arti, and testing with `chutney`.
  - Building your own private or custom network.
- **tor-running-relays-bridges-and-hardware** (§13.5, handbook §2–§6): running the infrastructure.
  - Middle and guard relays, obfs4 and WebTunnel bridges, Snowflake proxies, and exit relays with their prerequisites.
  - Gateways and DNS-leak prevention, Raspberry Pi, travel-router and two-box builds, and the SecureDrop architecture.
  - A verification checklist, and legal, ethical and abuse handling.

## How to read it

- **Section numbers are shared by all 8 skills.** A pointer written §N → `skill` means section N, in that skill.
- **Sections stand alone.** Read only the one you need.
- **Every claim is tagged by how long it will hold.** It is a stable protocol fundamental, a detail tied to a version, or fast-moving censorship status.
- **Compiled in September 2026.** A currency snapshot flags what goes stale first, §10 above all.

## Where the text comes from

The skills derive from two compiled references, both compiled 16 September 2026:

- a deep dive covering §1–§16;
- an operations handbook covering the configuration and code.

The skills carry that material in full, reorganized so a task loads only the part it needs. The source documents are deliberately not committed under `docs/`. That folder feeds vibey's own published book and research paper.
