# Business Valuation

Helps you work out what a company or non-profit is worth, and buy or sell one with your eyes open.

**Use it when** you are valuing, buying or selling a business, studying a deal market, or facing a non-profit merger or sale. It is a reference to look things up in.

```text
/plugin install business-valuation@vibey
```

## Before you rely on it

It is educational and procedural. It is **not** investment, legal, tax, accounting or valuation-opinion advice.

Every default percentage in the toolkit is a placeholder.

## Skills

The reference is split into 9 skills, so a task loads only the part it needs.

- **bizval-concepts-standards-and-market-structure** (§0–§4): the basics.
  - Standards, premises and levels of value.
  - The income, market and asset approaches.
  - Who values businesses and by what standards.
  - The deal market by company size, its documents, and the non-profit frame.
- **bizval-market-analysis-and-timing** (§5–§9): how to research deal markets and multiples, how each indicator misleads, what drives prices (rates above all), market regimes, and an October 2026 snapshot.
- **bizval-valuing-a-private-company** (§10–§15): valuing one private company, with verified worked examples.
  - Normalizing earnings (removing one-off and owner-specific items).
  - A regression of multiples, WACC (cost of capital) and DCF (discounted cash flow).
  - The asset approach, discounts, and the bridge from enterprise value to equity.
- **bizval-buyer-playbook** (§16–§20): what you can afford, finding targets, and the letter of intent (LOI) and deal structure. Also SBA and other financing, taxes, leveraged buyout (LBO) sensitivity, diligence and closing.
- **bizval-seller-playbook** (§21–§25): getting ready, pricing, advisors and process, comparing offers by present value (PV), asset versus stock sales, QSBS (qualified small business stock), and alternatives to selling.
- **bizval-diligence-startups-public-and-disputes** (§26–§30): deep diligence and fraud, venture-backed startups, public-company basics, 409A, ESOP and ASC matters, and disputes.
- **bizval-nonprofit-valuation-and-transactions** (§31–§34): non-profits have no owners and no equity price, so they get their own treatment.
  - Merger, affiliation, dissolution and sale to a for-profit.
  - Fair market value (FMV), IRC §4958 and diligence.
- **bizval-nonprofit-financial-health-and-impact** (§35–§38): a sector snapshot, reading Form 990 and audits, ratios and stress tests, social return on investment (SROI), evaluators and playbooks.
- **bizval-reference** (§39–§43): misconceptions, what moved as of October 6, 2026, the key works and data sources, formulas, and the method with its confidence levels.

## Run the toolkit

`scripts/bizval.py` needs only `numpy` and `pandas`. From this plugin's directory, run its verified examples:

```bash
python3 scripts/test_bizval.py
```

The examples use synthetic data, so the true answer is known. In one of them, a multiples regression recovers the true drivers of price. Its median error in enterprise value is 1.7%. A median multiple gives 16.4%, and a size-band median gives 12.1%.

The script also checks DCF identities, the present value of deals, SBA debt capacity, LBO sensitivity, asset-versus-stock and QSBS arithmetic, and startup and non-profit calculations.

## How to read it

- **Section numbers (§0–§43) are shared by all the skills.** `§N → skill` means section N, in that skill.
- **Dated figures are kept in a few sections**, so the lasting method does not go stale with them. They cover rates, equity risk premium, deal multiples, SBA rules, tax rules and giving data.
- **Current to October 6, 2026.**
- **⚠️ marks a claim** that rests on a single or commercially motivated source.

## Keep it current

The method is stable. When you refresh it, update in this order:

1. §40 of `bizval-reference` first: rates, Kroll ERP and risk-free rate, BizBuySell and GF Data, SBA SOP, tax rules, Giving USA, and non-profit stress data.
2. Then §9.3, §28.2 and §35.

Check any item marked ⚠️ single-source before you reuse it.

## Related plugins

- `home-valuation`
- `car-valuation`
