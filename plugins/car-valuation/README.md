# Car Valuation

Helps you work out what a car is worth, and buy or sell it without being caught out.

**Use it when** you are researching the car market, pricing one vehicle, buying, selling or weighing a lease. It is a reference to look things up in. It does not teach the subject from the start.

```text
/plugin install car-valuation@vibey
```

## Before you rely on it

- **Not advice.** The material is educational and procedural. It is not legal, tax, lending, insurance or mechanical advice.
- **Dated figures expire.** Indices, prices, loan data, credits, fees and rules are current to October 6, 2026. They are kept in a few sections, so the lasting method does not rot.
- **Weak sources are marked.** A claim that rests on a single or commercially motivated source carries ⚠️. Verify single-source items before you reuse them.
- **Toolkit defaults are placeholders.** That covers every default percentage in it.

## Skills

The reference is split into 7 skills, so a task loads only the part it needs.

- **carval-concepts-methods-and-market-structure** (§0–§4):
  - What a car's "value" means: MSRP, invoice, transaction price, retail, private-party, trade-in, instant offer, wholesale, insurance actual cash value (ACV) and collector.
  - Valuation approaches, who produces which number, sales channels, the FTC Used Car Rule, fees, and tax and credit rules.
- **carval-market-analysis-and-timing** (§5–§9): a research procedure, the Manheim, KBB and loan indicators and their pitfalls, transaction prices, days' supply, incentives, segments, market regimes, and an October 2026 snapshot.
- **carval-valuing-a-specific-vehicle** (§10–§15): pricing one car with comparable sales (comps), an adjustment grid, a regression cross-check and the price guides. It includes EV, classic and branded-title cases and a verified worked example.
- **carval-buyer-playbook** (§16–§20): budget, financing, out-the-door (OTD) price negotiation, the dealer's finance and insurance office (F&I), private-party purchase, and decision rules.
- **carval-seller-playbook** (§21–§25): loan payoff and equity, comparing channels by net cash, preparing the car, a scam-proof sale process, and special cases.
- **carval-diligence-risk-and-ownership-economics** (§26–§30): pre-purchase inspection (PPI), history and title, fraud patterns, total cost of ownership (TCO), lease versus buy, EV versus gas, specialty cases, and consumer remedies.
- **carval-reference** (§31–§35): misconceptions, what moved as of October 6, 2026, key data sources, formulas, and method and confidence.

## Try the toolkit

`scripts/carval.py` needs only `numpy` and `pandas`. To check it, run this from the plugin's directory:

```bash
python3 scripts/test_carval.py
```

The test simulates a used-car market with known true prices and confirms the tools recover them. Median error over 120 random subjects:

| Method | Median error |
|---|---|
| Naive average | 4.4% |
| Adjusted comps | 1.1% |
| Regression | 1.1% |
| Triangulated | 0.7% |

## How to read it

- **Section numbers §0–§35 are shared by all 7 skills.** `§N → skill` means section N, in that skill.
- **Sections stand alone.** Read only the one you need.
- **Every claim is tagged by how long it will hold.** It is a stable fundamental, a detail tied to a version, or a contested question.

## Keeping it current

The method is stable. Update the figures in this order:

1. §32 of `carval-reference`: Manheim, average transaction price (ATP), loans, negative equity, EV credits and prices, fees and rules.
2. §4.3–§4.4.
3. §9.3.

## Related plugins

This pack is a companion to the `home-valuation` and `business-valuation` plugins.
