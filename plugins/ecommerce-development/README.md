# eCommerce and Payments Development

Helps you build online stores and payment systems, from the first authorization to settlement and refunds.

**Use it when** you design a checkout, integrate a payment provider or run billing. It is a reference to look things up in. It does not teach the subject from the start.

```text
/plugin install ecommerce-development@vibey
```

## Before you rely on it

This is an engineering document, not legal, tax or financial advice.

## Skills

The reference is split into 4 skills, so a task loads only the part it needs.

- **ecommerce-payments-architecture-and-integration** (§0–§4):
  - Basics: routing, system architecture, and the payment lifecycle (authorization, capture, settlement, refunds).
  - Integration: idempotency, webhooks, reconciliation and state machines.
  - Providers: payment service providers (PSPs), gateways and the platform layer.
- **ecommerce-payment-methods-sca-fraud-and-pci** (§5–§8):
  - Paying: payment methods and rails, strong customer authentication (SCA) and 3-D Secure.
  - Losses: authorization rates, decline handling, fraud and chargebacks.
  - Card security: PCI DSS scope and the SAQ A trap.
- **ecommerce-billing-tax-platforms-and-checkout** (§9–§14):
  - Money: subscriptions and billing, marketplaces and payouts, tax and cross-border sales.
  - Store: platforms from Shopify to headless and custom builds, then catalog, cart and checkout conversion.
  - New: agentic commerce protocols, where software agents buy.
- **ecommerce-reference** (§15–§20): anti-patterns, contested questions, what is current, the key works, a quick reference, and sources and method.

## How to read it

- **Section numbers are shared by all 4 skills.** `§N → skill` means section N, in that skill.
- **Sections stand alone.** Read only the one you need.
- **Every claim is tagged by how long it will hold.** It is a stable fundamental, a detail tied to a version, or a contested question.
- **Checked in August 2026.** A snapshot flags what will go out of date first.
