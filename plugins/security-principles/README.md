# Security Principles

Helps you find what could go wrong in a system and choose the right defense. It covers classic security design, threat modeling, and the risks that come with AI.

**Use it when** you are designing a system, reviewing its security, or adding AI features to it.

```text
/plugin install security-principles@vibey
```

## Skills

- **cybersecurity-principles**: the ideas under good security design, including the Saltzer-Schroeder principles, the CIA triad (confidentiality, integrity, availability), Zero Trust, and defense in depth.
- **threat-modeling-playbook**: three ways to list threats before an attacker does (STRIDE, PASTA, LINDDUN), and how to map them to MITRE ATT&CK.
- **ai-era-security**: a June 2026 field guide. It covers the OWASP LLM Top 10 and Agentic Top 10, post-quantum cryptography (FIPS 203/204/205), the EU AI Act, and Microsoft Entra Agent ID.
- **ai-security-practices**: securing AI systems written in Python and TypeScript/Next.js. It covers prompt injection defense, the OWASP LLM and ASI Top 10 lists, MCP and RAG security, guardrails, and the NIST AI RMF.
- **confidential-ai-inference**: an October 2026 reference on hiding prompts, outputs and weights from the cloud operator, in a way you can verify.
  - Hardware: trusted execution environments (AMD SEV-SNP, Intel TDX, Arm CCA, NVIDIA GPU confidential computing).
  - Proof: RATS remote attestation (RFC 9334), attested TLS, transparency logs, and zkML.
  - Privacy in transit: Oblivious HTTP (RFC 9458).
  - Practice: a reference architecture and a deployment checklist.
