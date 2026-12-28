# AWS, GCP and Azure Deep Dive

Helps you compare the three big cloud providers and see where their designs really differ, apart from the marketing.

**Use it when** you are choosing a provider, designing on one, or planning a migration. It is a reference to look things up in. It does not teach the subject from the start.

```text
/plugin install aws-gcp-azure-deep-dive@vibey
```

## Skills

The reference is split into 5 skills, so a task loads only the part it needs.

- **hyperscaler-framing-responsibility-identity-and-hierarchy** (§0–§4): what actually differs, what you and the provider are each responsible for, identity and access, and how resources are organized. Identity is where the providers really diverge.
- **hyperscaler-networking-compute-containers-and-serverless** (§5–§8): networking, compute, containers and Kubernetes, and serverless.
- **hyperscaler-storage-databases-analytics-and-observability** (§9–§13): storage, databases, analytics, AI and machine learning services, and observability.
- **hyperscaler-cost-reliability-iac-lock-in-and-migration** (§14–§18): how costs work, reliability and service level agreements (SLAs), infrastructure as code, migration, and an honest account of lock-in and multi-cloud.
- **hyperscaler-reference** (§19–§26): anti-patterns, which service matches which across providers, what moved, misconceptions, key numbers, resources, a quick reference, and the method.

## How to read it

- **Section numbers are shared by all 5 skills.** `§N → skill` means section N, in that skill.
- **Sections stand alone.** Read only the one you need.
- **Every claim is tagged by how long it will hold.** It is a stable fundamental, a detail tied to a version, or a contested question.
- **Checked in August 2026.** A currency snapshot lists what will go out of date first.
