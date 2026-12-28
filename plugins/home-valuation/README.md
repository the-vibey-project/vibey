# Home Valuation

Helps you work out what a house is worth when you are buying or selling it, and research the local market.

**Use it when** you are pricing an offer or a listing, checking an online estimate, or vetting a property.

```text
/plugin install home-valuation@vibey
```

## Before you rely on it

**This is not appraisal, legal, tax, lending or investment advice.** It explains concepts and procedures.

**Dated facts are current to October 6, 2026.** These include rates, loan limits, market statistics and the status of litigation. They are kept in a few sections, so the method does not go stale with them.

**Watch for ⚠️.** It marks claims that rest on a single source or a commercially motivated one. Verify them before reusing them.

## Skills

The reference is split into 7 skills, so a task loads only the part it needs.

- **homeval-concepts-methods-and-market-structure** (§0–§4): what "value" means and the three ways to estimate it. Also who gives opinions of value: appraisal, agent's market analysis, broker opinion, automated model and tax assessment. It covers the rules after the NAR settlement and UAD 3.6 (the appraisal change).
- **homeval-market-analysis-and-timing** (§5–§9): studying a market from the whole economy down to one street. It defines each indicator and how it misleads, plus rate and insurance effects, market conditions, and an Oct 2026 snapshot.
- **homeval-comps-adjustments-and-avms** (§10–§15): choosing comparable sales, an adjustment grid, an adjustment for time, a regression cross-check, automated model (AVM) error, and a **verified worked example**.
- **homeval-buyer-playbook** (§16–§20): a budget worked back from the payment, the agent agreement, an offer ladder, a 30-day timeline, and renting versus buying.
- **homeval-seller-playbook** (§21–§25): a net sheet, pricing for the market, the return on preparation work, offers, taxes and special situations.
- **homeval-diligence-risk-and-investment** (§26–§30): checks before buying, insurance and climate risk, valuing rentals and flips by income, specialty valuations, fraud and fair housing.
- **homeval-reference** (§31–§35): misconceptions, **what moved (Oct 6, 2026)**, key data sources, formulas, and the method with its confidence.

## Run the toolkit

`scripts/homeval.py` needs only `numpy` and `pandas`. From this plugin's directory, run the test:

```bash
python3 scripts/test_homeval.py
```

It builds a synthetic market with a known true price and checks that the tools recover it. The errors are +0.38% from comparable sales, -1.54% from regression and -0.39% combined.

## How to read it

- **Section numbers §0–§35 are shared by all 7 skills.** `§N → skill` means section N, in that skill.
- **The method is stable, but the numbers move.** Update **§32 of `homeval-reference` first**: rates, NAR and Redfin statistics, UAD dates, loan limits and litigation status. Then update §4.5 and §9.3.

## Related plugins

`car-valuation` and `business-valuation` are companions to this one.
