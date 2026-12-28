# Money on the Internet

Helps you choose between **Bitcoin, Ethereum, Monero, PayPal and Stripe**, and understand what each one is actually doing.

**Use it when** you are picking a way to move money, using one, or developing on one. It is a reference, not a tutorial.

```text
/plugin install money-on-the-internet@vibey
```

## Before you rely on it

**This is an engineering and usage guide. It is not investment, legal, tax, or compliance advice.** The regulatory sections tell you what to ask your counsel, not what your obligations are.

## Skills

The reference is split into 7 skills: one per system, plus a start-here and a decision guide.

- **money-start-here-and-the-five-systems**: how the pack was built and how to trust it. It compares the five on what they are, their native asset, who can censor or reverse a payment, finality, programmability, privacy and headline cost. It also gives learning paths by goal.
- **money-bitcoin** (§1–§7): why there are no balances, only unspent outputs (UTXOs).
  - The protocol mechanics that matter, using Bitcoin well and the Lightning Network.
  - 2026 mining economics, developing on Bitcoin, and the v30 governance fight **[CONTESTED]**.
- **money-ethereum** (§1–§5): the "world computer" model, proof of stake and the two-program node **[DURABLE]**.
  - Upgrades shipped and coming (heavily dated), and using Ethereum.
  - Developing with Solidity and Foundry, security, decentralized finance (DeFi) and MEV.
- **money-monero** (§1–§7): what it is and the honest trade-off.
  - The privacy stack **[DURABLE]**, the FCMP++ upgrade **[VERSIONED]** and the Qubic affair **[CONTESTED]**.
  - Why getting access is the hard part, developing on Monero, and an assessment.
- **money-paypal** (§1–§6): what it is, using it, and the US fee schedule effective 1 Sept 2026. Also PayPal's dollar token PYUSD and its 2026 strategy **[VERSIONED]**, developing on it, and PayPal versus Stripe versus both.
- **money-stripe** (§1–§7): what it is and its core API mechanics **[DURABLE]**.
  - Integration patterns from easiest to most control, and compliance.
  - Money-movement products and pricing.
  - The Bridge–Privy–Tempo stablecoin stack **[VERSIONED]** and the regulatory backdrop.
- **money-choosing-a-rail-and-shared-patterns** (§1–§5): a side-by-side view and rules of thumb. Then four engineering patterns that apply everywhere, a study plan and the key official documentation.

## How to read it

The two sides fail in different ways:

- **Crypto: deployed code or a held key is money in public.** There is no chargeback and nobody to call. The risks are theft, loss and protocol risk.
- **Traditional payments: money is data with a counterparty and a regulator.** There *is* someone to call, and they can freeze you, reverse you and hold 90-day reserves. The risks are duplicate payments, mishandled webhooks, records that stop matching, and account risk.

Monero sits at the far end of the crypto side. It buys privacy and interchangeable coins at the price of exclusion from most regulated places to buy.

Every claim carries a durability tag:

- **[DURABLE]**: mechanics that do not expire, such as UTXO versus account models, EVM storage layout, idempotency keys and checks-effects-interactions.
- **[as of …]**: claims that will change, such as a fee, a fork date or a client version. Each has a link so you can check it again.
- **[CONTESTED]**: sources genuinely disagree, and both positions are shown.

Where a search found nothing, the guide says so instead of filling the gap with a guess. Section numbers are **per skill**, not shared, because each chapter stands on its own.

## Related plugins

This one helps with "which of these should I use". For "how do I build this kind of thing", use:

- `cryptocurrency-development`: blockchain engineering at the protocol and application layers, for any chain.
- `ecommerce-development`: payment lifecycle, integration, payment providers and gateways, methods and rails.
