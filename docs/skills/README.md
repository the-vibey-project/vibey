---
description: "Reference for vibey-skills, the Claude Code plugin marketplace and skills CLI inside vibey-engine: install, every plugin, the retrieval engine, and how vibey's loops use it."
---

# vibey-skills: install source-cited skills into Claude Code or any agent

> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** vibey-skills is a marketplace of 153 Claude Code plugins
> holding 826 Agent Skills. Each skill is a long, source-cited reference document that an agent
> loads when a task matches.
>
> - **In Claude Code:** run `/plugin marketplace add the-vibey-project/vibey`, then
>   `/plugin install <plugin>@vibey`.
> - **In any other agent:** `vibey-skills install`, part of `vibey-engine`, copies skills into
>   `~/.claude/skills`.

[![Ships in vibey](https://img.shields.io/pypi/v/vibey-engine?label=ships%20in%20vibey)](https://pypi.org/project/vibey-engine/)
[![CI](https://github.com/the-vibey-project/vibey/actions/workflows/ci.yml/badge.svg)](https://github.com/the-vibey-project/vibey/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/the-vibey-project/vibey/blob/develop/LICENSE)

## What it covers

An agent can be confidently wrong about a subject it half knows. The catalogue began with the
parts of software engineering where that happens most:

- **Security:** security, compliance, penetration testing and identity automation (Okta).
- **Delivery and cloud:** Azure, DevSecOps, architecture, quality engineering and process.
- **Data and AI:** AI/ML and data engineering.
- **Apps and design:** frontend, mobile, desktop, smart TV, game development and UI/UX design.
- **Low-level and emerging systems:** systems programming, embedded and IoT, blockchain and
  quantum computing.
- **Writing:** technical writing.

It now also covers the physical sciences and engineering, business and finance, law, health,
crafts, faith and family, and more. [The table below](#plugins) lists every plugin.

### Where it lives now

`vibey-skills` is part of the [the-vibey-project/vibey](https://github.com/the-vibey-project/vibey)
monorepo. The skills are in [`plugins/`](https://github.com/the-vibey-project/vibey/tree/develop/plugins), and the CLI is under
`src/vibey/*/skills/` (vibey ADR-0021).

It is no longer published on its own. It ships inside the
[`vibey-engine`](https://pypi.org/project/vibey-engine/) package, so `pip install vibey-engine`
installs it (vibey ADR-0037).

It was formerly called **vibe-engineering-skills**. [NOTICE.md](https://github.com/the-vibey-project/vibey/blob/develop/docs/skills/notice.md) records
where it came from.

## Why use it: keep the agent fast and correct

"Vibe engineering" is the disciplined counterpart to vibe coding. These skills are its reference
layer.

- **Each skill is a full document.** A `SKILL.md` is a long, source-cited reference written so
  that a model can act on it. Examples are STRIDE → MITRE ATT&CK, NIST 800-171 control families,
  Okta Workflows record caps and React Native New Architecture.
- **Claude loads a skill by itself.** It does so when a task matches the skill's trigger
  description.
- **There is one copy of every skill.** `plugins/` is the marketplace tree Claude Code reads. The
  wheel maps that same tree in at build time.
- **The CLI has no runtime dependencies of its own.** It resolves nothing at run time.
- **Any harness that reads `SKILL.md` can use them.** Skills install into `~/.claude/skills`.
- **Nothing is overwritten by default.** `install` skips skill directories that already exist and
  tells you which. To replace them you must pass `--force`.

## Quick start

### In Claude Code

1. Add the monorepo as a marketplace:

   ```text
   /plugin marketplace add the-vibey-project/vibey
   ```

2. Install a plugin you want:

   ```text
   /plugin install security-principles@vibey
   ```

3. Browse everything:

   ```text
   /plugin
   ```

That one address serves every plugin in the family: these 153 and vibey-gh's four.

### With the CLI, for any other agent

The `vibey-skills` command installs the same skills for any agent that reads `SKILL.md`. It ships
in the `vibey-engine` package.

1. Install the package:

   ```bash
   uv tool install vibey-engine
   ```

   `pipx install vibey-engine` and `pip install vibey-engine` work too.

2. See what is there:

   ```bash
   vibey-skills list
   ```

3. Copy the plugins you want into `~/.claude/skills`:

   ```bash
   vibey-skills install security-principles azure-cloud-infra
   ```

`vibey-skills install --all` copies all 834 skills: the 826 above, and the 8 in vibey-gh's plugins.

`vibey-skills list` prints each plugin with its version, category and skills:

```console
$ vibey-skills list
aerospace-engineering  (0.1.0, aerospace, 5 skills)
  - aero-aerodynamics-airfoils-and-compressible-flow
  - aero-drones-launch-vehicles-flight-test-and-design
  - aero-performance-stability-and-propulsion
  - aero-reference
  - aero-structures-aeroelasticity-and-avionics

agile-delivery  (0.1.0, engineering-process, 3 skills)
  - delivery-velocity
  - engineering-metrics
  - security-first-agile
…
```

To run it once without installing anything permanently:

```bash
uvx --from vibey-engine vibey-skills list
```

### If you used an older address

The monorepo's root manifest is now the only marketplace. `vibey-skills` is no longer a separate
PyPI project, so two older routes are retired (vibey ADR-0037):

- the `/plugin marketplace add the-vibey-project/vibey-skills` shortcut;
- the packaged `<plugin>@vibey-skills` route.

The manifests are generated, so nothing is duplicated by hand. `vibey-gh marketplace` renders the
root `.claude-plugin/marketplace.json` from `plugins/.claude-plugin/marketplace.json` (vibey
ADR-0034). It also renders the packaged copy that ships inside `vibey-engine`.

The `vibe-skills` command still works, as a deprecated alias of `vibey-skills`.

## Every `vibey-skills` command

| Command | What it does |
|---|---|
| `list` | List plugins and their skills |
| `install` | Copy skills into `~/.claude/skills` |
| `path` | Print the packaged plugins root |
| `marketplace` | Print the packaged marketplace folder |
| `index build` / `index inspect` | Build or inspect a local search index |
| `search` | Search the indexed skill sections |
| `packet` | Compile a bounded context packet for an agent |
| `evaluate` | Score retrieval against a gold case set |
| `--version` | Print the version |

**`install [PLUGIN ...] [--all] [--dest DIR] [--link] [--force] [--dry-run]`**

- `--all` installs every plugin's skills.
- `--dest` copies into another folder.
- `--link` symlinks instead of copying.
- `--force` replaces skill directories that already exist. Without it, `install` skips each one
  and names it.
- `--dry-run` writes nothing.

**`packet --request R --output O --manifest M [--index I] [--budget B]`**

- `--request`, `--output` and `--manifest` are required.

**`marketplace`** prints the folder that holds `.claude-plugin/`, for
`/plugin marketplace add <folder>`.

**`index`** works on a deterministic local full-text (FTS5) index of every `SKILL.md`.

The [usage docs](https://github.com/the-vibey-project/vibey/blob/develop/docs/skills/usage.md) cover the options.

## How vibey's loops use this marketplace

vibey's loops are the runners that do its coding work. They get their plugins through the loop
capability bundle (ADR-0103):

- You declare marketplaces, plugins and MCP servers in your own `vibey.toml`.
- The content is locked by hash.
- Nothing is fetched except on your word.

The `vibey-engine` wheel ships a copy of this marketplace, named `vibey`, and that copy is the
default. The default bundle gives every loop the `currency-research` plugin
(`src/vibey/capabilities/runners/models/defaults.py`).

These commands manage the bundle:

- `vibey loops marketplace add|update|list`
- `vibey loops plugin`
- `vibey loops mcp`
- `vibey loops skills list`
- `vibey loops snapshots`

claudeloop and the local runner read the locked snapshot through `--capabilities`. codexloop does
not take one.

## Migrating from vibe-engineering-skills

2.0.0 renames the project; the 18 plugins and 71 skills are unchanged. <!-- counts:historical -->

1. Uninstall the old package with the tool that installed it:

   ```bash
   pip uninstall vibe-engineering-skills
   uv tool uninstall vibe-engineering-skills
   ```

2. Add the marketplace again under its new name.

Skills already copied into `~/.claude/skills` need no change.

| 1.x (`vibe-engineering-skills`) | 2.0.0 (`vibey-skills`) |
|---|---|
| `pip install vibe-engineering-skills` | `pip install vibey-engine` |
| `import vibe_engineering_skills` | No `vibey_skills` package |
| `vibe-engineering-skills`, `vibe-skills` | `vibey-skills` |
| `/plugin marketplace add TheViziusGroup/vibe-engineering-skills` | `/plugin marketplace add the-vibey-project/vibey` |
| `<plugin>@vibe-engineering-skills` | `<plugin>@vibey` |
| theviziusgroup.github.io/vibe-engineering-skills | [`docs/skills/`](https://github.com/the-vibey-project/vibey/tree/develop/docs/skills) in the vibey monorepo |

- **Package:** there is no separate `vibey-skills` project on PyPI (vibey ADR-0037).
- **Python import:** the code is under `src/vibey/*/skills/`.
- **CLI:** `vibe-skills` is kept as a deprecated alias. The long form is gone.

## Plugins

The versions, categories and skill counts below match `plugins/*/` and
`.claude-plugin/marketplace.json`, and a test fails if a row disagrees. Every skills plugin has its
own `README.md` with the full skill list and trigger descriptions.

| Plugin | Version | Category | Skills | Covers |
|---|---|---|---|---|
| [aerospace-engineering](https://github.com/the-vibey-project/vibey/tree/develop/plugins/aerospace-engineering) | 0.1.0 | aerospace | 5 | Reynolds & Mach, how lift actually works, airfoils & planform, the drag breakdown, shocks & transonic rise, Breguet range, static & dynamic stability, engine cycles, load paths & V-n, fatigue & composites, flutter & control reversal, fly-by-wire, multirotor dynamics & BVLOS rules, launch vehicles, flight test & certification |
| [agile-delivery](https://github.com/the-vibey-project/vibey/tree/develop/plugins/agile-delivery) | 0.1.0 | engineering-process | 3 | Security-First Scrum, delivery velocity, engineering metrics |
| [ai-and-data](https://github.com/the-vibey-project/vibey/tree/develop/plugins/ai-and-data) | 0.2.0 | ai | 4 | Data engineering, AI/ML landscape, RAG & agents, LLM cost optimization & compression |
| [ai-chatbot-strategy](https://github.com/the-vibey-project/vibey/tree/develop/plugins/ai-chatbot-strategy) | 0.1.0 | ai | 4 | Chatbot fundamentals, RAG for business, build/deploy, ROI |
| [algorithms-deep-dive](https://github.com/the-vibey-project/vibey/tree/develop/plugins/algorithms-deep-dive) | 0.1.0 | computer-science | 5 | Choosing structures, the machine model (cache/branches/SIMD), hash tables, trees & the B-tree/LSM divide, sorting, searching, graphs, strings, DP, probabilistic & streaming structures, vector search, concurrency, measurement |
| [arm-architecture-deep-dive](https://github.com/the-vibey-project/vibey/tree/develop/plugins/arm-architecture-deep-dive) | 0.1.0 | hardware | 6 | What "ARM" names, the licensing model, Cortex-A/R/M & Neoverse, ARMv7 to ARMv9, AArch64 registers & instructions, exception levels EL0-EL3, the weak memory model & barriers, MMU translation regimes, NEON/SVE/SVE2/SME, atomics & LSE, floating point, TrustZone, pointer authentication, BTI & MTE, CCA & realms, big.LITTLE & DynamIQ, GIC & timers, AMBA & coherency, trusted firmware boot, virtualization & stage-2, Cortex-M, AAPCS & toolchain, porting from x86, PMU performance analysis |
| [art-theory-fundamentals](https://github.com/the-vibey-project/vibey/tree/develop/plugins/art-theory-fundamentals) | 0.1.0 | arts | 5 | Descriptive vs evaluative vs interpretive claims, the elements, value structure, colour models, composition, pictorial space & perspective, materiality, beauty & the sublime, taste, theories of art & the definition problem, art & ethics, modernism→contemporary, the canon problem, iconology, semiotics, critical lenses, intention, how to look, the market |
| [assembly-programming](https://github.com/the-vibey-project/vibey/tree/develop/plugins/assembly-programming) | 0.1.0 | systems-programming | 4 | x86-64/AArch64/RISC-V, ABIs, toolchains, disassembly, performance, SIMD, systems & constant-time asm, inline asm |
| [automotive-software](https://github.com/the-vibey-project/vibey/tree/develop/plugins/automotive-software) | 0.2.0 | automotive | 5 | E/E architecture & the zonal shift, CAN & Automotive Ethernet, AUTOSAR Classic/Adaptive, real-time scheduling, ISO 26262 ASIL & decomposition, SOTIF, ISO/SAE 21434 & UN R155/R156, UDS diagnostics, OTA flashing, ADAS & the validation problem, ASPICE, HIL testing, supply chain |
| [aws-gcp-azure-deep-dive](https://github.com/the-vibey-project/vibey/tree/develop/plugins/aws-gcp-azure-deep-dive) | 0.3.0 | cloud-infrastructure | 5 | What genuinely differs vs naming, shared responsibility, IAM vs Entra vs GCP resource model, org hierarchy, VPC & private connectivity, compute families, managed Kubernetes, serverless cold starts, storage classes, databases, warehouses, AI services, observability, cost mechanics & egress, SLAs, IaC, honest lock-in, migration, service equivalence |
| [azure-cloud-infra](https://github.com/the-vibey-project/vibey/tree/develop/plugins/azure-cloud-infra) | 0.2.0 | cloud-infrastructure | 3 | Azure RBAC, Kubernetes IaC, Azure service catalog |
| [banking-swift-and-payment-networks](https://github.com/the-vibey-project/vibey/tree/develop/plugins/banking-swift-and-payment-networks) | 0.1.0 | finance | 6 | What a payment is, how deposits are created, central bank reserves, RTGS vs deferred net settlement, clearing, netting & Herstatt risk, correspondent banking & nostro/vostro, what SWIFT actually is, MT to ISO 20022, gpi tracking, sanctions & network governance, CIPS & SPFS, Ripple vs XRP vs the XRP Ledger, XRPL consensus & the built-in DEX, Ripple's products, the SEC litigation, FedNow, UPI, Pix & SEPA Instant, stablecoin reserves & run risk, retail & wholesale CBDCs, tokenized deposits, KYC/AML & de-risking, SWIFT-related heists & the CSP, remittance costs |
| [biblical-languages-texts-archaeology-and-history](https://github.com/the-vibey-project/vibey/tree/develop/plugins/biblical-languages-texts-archaeology-and-history) | 0.1.0 | religion | 9 | Why the disciplines are one pipeline, the settled/majority/contested/as-of-2026 markers kept on every claim, the three layers of a printed Hebrew Bible & ketiv/qere, the Aleppo & Leningrad codices, the linguistic-dating fight, the unsolved Hebrew verbal system, Biblical Aramaic, hesed & nephesh & 'almah, Koine & the papyri, verbal aspect & deponency, the Septuagint's legend vs reality & its Vorlage, the Vetus Latina & the composite Vulgate, the horned Moses & do penance & the Comma Johanneum, Luther's September Testament & the added allein, how the KJV was actually made & how much of it is Tyndale's, the formal-to-functional spectrum, committee workflow & the root fallacy & gender language & the divine name, minority-language field translation & back translation & AI drafting, copying errors & the harder and shorter readings after Royse, Erasmus to NA29 & the ECM, how many manuscripts there really are, the CBGM & the initial text, the famous variants, Hebrew Bible pluriformity & BHQ vs HBCE, Codex H & Enoch, stratigraphy & the Harris Matrix, radiocarbon & the Hallstatt plateau, ancient DNA & the architectural bias, the inscriptions from Merneptah to Gallio, the Low Chronology & Khirbet Qeiyafa & Jericho, reading an archaeology headline, external & internal criticism, the argument from silence & parallelomania, the Synoptic Problem & Q, the quests & the critique of the criteria, what historians broadly agree on about Jesus, the Museum of the Bible forgeries & the James Ossuary & the Gospel of Jesus' Wife, three verses through the whole pipeline, learning paths, free tools, the glossary & the eleven open questions |
| [biology-chemistry-foundations](https://github.com/the-vibey-project/vibey/tree/develop/plugins/biology-chemistry-foundations) | 0.1.0 | life-sciences | 5 | Atoms & periodicity, bonding & VSEPR, intermolecular forces, thermodynamics, kinetics, equilibrium & acid-base, redox & electrochemistry, organic mechanism, spectroscopy, biomolecules, enzymes, metabolism, membranes, cell architecture & signalling, evolution |
| [biomedical-engineering-technical](https://github.com/the-vibey-project/vibey/tree/develop/plugins/biomedical-engineering-technical) | 0.1.0 | life-sciences | 5 | Physiological signal processing, imaging modality physics & DICOM traps, clinical data, clinical ML (prevalence, calibration, shortcut learning), bioinformatics, structural & systems biology, PK/PD, biomechanics, biomaterials, tissue engineering, neural interfaces, biostatistics |
| [building-a-cryptocurrency](https://github.com/the-vibey-project/vibey/tree/develop/plugins/building-a-cryptocurrency) | 0.1.0 | blockchain | 8 | A cryptocurrency as a replicated state machine with Sybil-resistant leader election & a fork-choice rule, the three reference architectures (Bitcoin UTXO/SHA-256d, Ethereum account/Gasper, Monero RandomX/mandatory privacy), the five design decisions & their costs, hash properties & the length-extension attack, ECDSA/Schnorr/Ed25519 & the nonce hazard, Merkle trees & Patricia tries & SPV, BIP-39/32/44/49/84/86 & descriptors, key management, proof of work vs proof of stake, fork choice & finality, building a UTXO chain end to end, building an account chain & the EVM & gas, ring signatures & stealth addresses & confidential amounts & zero-knowledge, peer-to-peer propagation, issuance & fee markets & supply caps, what actually loses money, and an ordered practical build guide |
| [building-a-homestead](https://github.com/the-vibey-project/vibey/tree/develop/plugins/building-a-homestead) | 0.1.0 | agriculture | 8 | Why most building failures are coordination failures, ground investigation & what sampling a handful of points really means, solar orientation, foundations & frost-line bearing & expansive clay, the gravity and lateral systems, shear walls & why a partially built structure has no lateral system, timber frame vs masonry vs concrete vs mass timber vs steel, the four control layers in order of importance, flashing, drying potential & the wall that cannot dry, roofs & ponding, concrete cover & curing, wood moisture movement, masonry movement joints, MEP, fire safety, construction sequencing, codes & permitting, ruminant digestion & VFAs, nutrient requirements, body condition scoring, species selection & gestation, housing & fencing, biosecurity & FAMACHA & refugia, EPDs & dystocia, continuous vs rotational vs mob grazing, stocking rate vs density, Animal Units, the Five Freedoms, soil science & CEC, fertility, growing degree days, rotation, IPM & economic thresholds, irrigation compared, an honest read on conventional/organic/regenerative/no-till, and the build and growing checklists |
| [business-marketing-sales-law](https://github.com/the-vibey-project/vibey/tree/develop/plugins/business-marketing-sales-law) | 0.1.0 | business | 5 | Unit economics (CAC/LTV/payback), strategy & positioning, org design, financing & dilution, what the advertising evidence shows, brand vs activation, attribution limits & incrementality, channels, pipeline & qualification, negotiation, forecasting & comp design, contracts, IP, employment classification, privacy, consumer protection, disputes — legal sections are orientation, not advice |
| [business-valuation](https://github.com/the-vibey-project/vibey/tree/develop/plugins/business-valuation) | 0.1.0 | finance | 9 | Standards, premises & levels of value, the three approaches, AICPA/ASA/NACVA/Rev. Rul. 59-60/ASC 820, the size-segmented deal market (SDE vs EBITDA), LOI, QoE, earnouts & working-capital pegs, deal-market indicators and how each lies, normalizing earnings, a regression of multiples, CAPM build-up, WACC & DCF, DLOM & minority discounts, the EV-to-equity bridge, SBA 7(a) & LBO sensitivity, LOI comparison on after-tax PV, asset vs stock, QSBS, startups & SAFEs, 409A & ESOP, disputes, non-profit transactions & §4958, Form 990 ratios, stress tests & SROI, plus a tested numpy/pandas toolkit |
| [cad-3d-printing](https://github.com/the-vibey-project/vibey/tree/develop/plugins/cad-3d-printing) | 0.2.0 | manufacturing | 5 | Geometry representations & kernels, file formats and what each loses, code-CAD (OpenSCAD vs OCCT), mesh repair, slicing & G-code, FDM/SLA/powder physics, design for additive, tolerances & fits, materials, generative design & lattices, automation pipelines, scanning & reverse engineering |
| [calculus-geometry-algebra](https://github.com/the-vibey-project/vibey/tree/develop/plugins/calculus-geometry-algebra) | 0.1.0 | mathematics | 6 | Vector spaces & the four fundamental subspaces, determinants, eigenvalues, inner products & orthogonality, spectral theorem & SVD, LU/QR/Cholesky, conditioning, the derivative, integration, Taylor series, multivariable & vector calculus, differential forms, Lagrange & KKT, ODEs, manifolds, tensors, Riemannian geometry, Lie groups |
| [car-valuation](https://github.com/the-vibey-project/vibey/tree/develop/plugins/car-valuation) | 0.1.0 | finance | 7 | What a car's value means (MSRP to wholesale & ACV), KBB/Edmunds/J.D. Power/Black Book/Manheim MMR compared, sales channels, the FTC Used Car Rule, dealer fees & trade-in tax credits, the Manheim index, ATP & days' supply, comps & the adjustment grid, a regression cross-check, EVs & battery health, classics & branded titles, out-the-door negotiation, F&I products, the private-party sale, PPI & history reports, odometer & title-washing fraud, TCO, lease vs buy, EV vs gas, lemon laws, plus a tested numpy/pandas toolkit |
| [chaos-theory](https://github.com/the-vibey-project/vibey/tree/develop/plugins/chaos-theory) | 0.2.0 | mathematics | 5 | What chaos is and is not, stretch-and-fold, flows & maps, linear stability, bifurcations, the logistic map & Feigenbaum universality, Lyapunov exponents, strange attractors, routes to chaos, fractal dimension, Poincaré sections, Hamiltonian chaos & KAM, Takens embedding & surrogate testing, control & synchronization, numerics |
| [christian-courtship](https://github.com/the-vibey-project/vibey/tree/develop/plugins/christian-courtship) | 0.1.0 | philosophy | 5 | Relational progression from friendship to covenant marriage, Protestant/Catholic/Orthodox dogma, Stanley commitment theory, Bowen differentiation, chastity, and risk calculus |
| [christian-marriage-and-family](https://github.com/the-vibey-project/vibey/tree/develop/plugins/christian-marriage-and-family) | 0.1.0 | religion | 5 | Biblical patriarchy, sacrificial male headship, executive domestic governance, authoritative child rearing, and filial piety triangulated across Protestant, Catholic, and Greek Orthodox traditions. |
| [christian-pastoral-care](https://github.com/the-vibey-project/vibey/tree/develop/plugins/christian-pastoral-care) | 0.1.0 | religion | 1 | Faith-integrated self-compassion: the evangelical theology of grace, gospel self-grace vs secular self-compassion, shame vs guilt & conviction vs condemnation, identity in Christ, spiritual disciplines as means of grace adapted for autistic & ADHD believers, lament, confession & community, the clinical evidence on self-compassion & religiously adapted therapy & where it runs out, red flags for referral, pastoral failure modes; pastoral & educational, not therapy |
| [civil-industrial-engineering-for-software-devs](https://github.com/the-vibey-project/vibey/tree/develop/plugins/civil-industrial-engineering-for-software-devs) | 0.1.0 | industrial-engineering | 5 | Why the engineering comparison recurs, loads & load paths, factor of safety & LRFD, steel/concrete/timber, foundations & soil, codes & standards, PE licensure & liability, failure analysis, construction sequencing, infrastructure, queueing & Little's Law, Theory of Constraints, lean & TPS, Six Sigma & SPC, work measurement, scheduling & inventory, human factors, reliability & FMEA, safety engineering & the hierarchy of controls, what transfers to software & what doesn't |
| [cloud-computing](https://github.com/the-vibey-project/vibey/tree/develop/plugins/cloud-computing) | 0.1.0 | cloud-infrastructure | 5 | Service/deployment models, provider landscape, primitives, Well-Architected trade-offs, 2025 outage lessons, FinOps, shared responsibility, EU Data Act sovereignty, observability, migration, multi-cloud, AI workloads |
| [communication-technologies](https://github.com/the-vibey-project/vibey/tree/develop/plugins/communication-technologies) | 0.1.0 | networking | 6 | The federated/proprietary divide, SMTP & email architecture, IMAP & POP, MIME, SPF, DKIM & DMARC, deliverability, S/MIME & PGP, the PSTN, SS7 & its trust model, VoIP, SIP & NAT traversal, VoLTE & VoNR, caller ID spoofing & STIR/SHAKEN, SMS & why it's weak for auth, MMS, RCS & the Universal Profile, the Signal protocol & double ratchet, the messaging landscape, iMessage & FaceTime, WebRTC, ICE/STUN/TURN, SFU vs MCU, team platforms, push, what E2EE actually protects, metadata, DMA interoperability, client-side scanning, emergency calling |
| [compliance-frameworks](https://github.com/the-vibey-project/vibey/tree/develop/plugins/compliance-frameworks) | 0.1.0 | security | 5 | NIST 800-171, PCI-DSS v4, SOC 2, CMMC/CUI, OWASP SAMM |
| [computer-hardware-and-data-centers](https://github.com/the-vibey-project/vibey/tree/develop/plugins/computer-hardware-and-data-centers) | 0.1.0 | hardware | 6 | Where the bottleneck actually lives, CPU architecture, the memory hierarchy, GPUs & accelerators, storage & NVMe, PCIe lanes & bifurcation, PSU sizing & transients, thermals & sustained clocks, specifying a build, assembly, UEFI & boot, overclocking honestly, troubleshooting, benchmarking, facility tiers, UPS/PDU & power distribution, air containment & liquid cooling, PUE & efficiency metrics, racks, leaf-spine networking, storage at scale, failure at scale, operations, AI infrastructure power density |
| [computer-peripherals-design-and-standards](https://github.com/the-vibey-project/vibey/tree/develop/plugins/computer-peripherals-design-and-standards) | 0.1.0 | hardware | 6 | The peripheral stack, USB descriptors, endpoints & transfer types, USB-C & Power Delivery, Thunderbolt & alt modes, wireless peripherals, I2C/SPI/UART, PCIe peripherals, HID & report descriptors, keyboard matrix scanning, debounce & rollover, mouse sensors & polling, displays, audio latency & buffers, printers & scanners, controllers & haptics, designing a custom peripheral, USB firmware stacks, PCB & mechanical design, enumeration debugging, driver & OS integration, measuring latency, USB-IF/CE/FCC certification, accessibility, BadUSB & DMA exposure |
| [consumer-bankruptcy](https://github.com/the-vibey-project/vibey/tree/develop/plugins/consumer-bankruptcy) | 0.1.0 | finance | 1 | Chapter 7 in South Carolina: the means test & six-month look-back, filing costs, fee waivers & installments, attorney flat fees, the timeline & automatic stay, the 341 meeting, surrendering a house or car, disclosure of lawsuits & business interests, SC exemptions, non-dischargeable debts, preferences & what to avoid before filing, credit effects, Chapter 13 & other alternatives; dollar figures dated October 2026; research reference, not legal advice |
| [content-engineering-pipeline](https://github.com/the-vibey-project/vibey/tree/develop/plugins/content-engineering-pipeline) | 0.3.0 | content | 8 | A sequential 14-phase method: your own governing postulates first, then falsifiable thesis, terrain mapping & verified argument investigation, book assembly & six-pass revision, novel conversion, screenplay architecture, AI hub film & five-spoke campaign, Amazon KDP & in-person distribution; volatile vendor, platform & KDP facts dated |
| [cooking-cleaning-waste-sciences](https://github.com/the-vibey-project/vibey/tree/develop/plugins/cooking-cleaning-waste-sciences) | 0.1.0 | food-and-environment | 5 | Heat transfer, protein denaturation & collagen, Maillard browning, starch/gluten/gels, emulsions, brining, pH, fermentation, leavening, pathogens & temperature control, HACCP, allergens, kitchen organization, restaurant economics, surfactants & soil types, water hardness, cleaning vs sanitizing vs disinfecting & the mixing dangers, wastewater treatment, landfills, recycling honestly, composting |
| [cryptocurrency-development](https://github.com/the-vibey-project/vibey/tree/develop/plugins/cryptocurrency-development) | 0.1.0 | blockchain | 4 | Protocol layer, clients, EIPs, EVM, Solidity, contract architecture, ERC standards, DeFi/MEV, testing, security, L2s, cross-chain, deployment |
| [cryptography-and-encryption](https://github.com/the-vibey-project/vibey/tree/develop/plugins/cryptography-and-encryption) | 0.1.0 | security | 6 | What cryptography doesn't solve, threat models, CSPRNGs & seeding, hash functions, MACs, symmetric modes & nonce rules, AEAD, RSA & elliptic curves, key exchange & forward secrecy, signatures, Argon2/scrypt/bcrypt, TLS handshake & config, PKI & chain validation, E2EE messaging & ratchets, disk encryption, timing & side channels, nonce reuse, padding oracles, key management & HSMs, crypto agility, zero-knowledge proofs, MPC & homomorphic encryption, blockchain cryptography, export control & lawful access |
| [currency-research](https://github.com/the-vibey-project/vibey/tree/develop/plugins/currency-research) | 0.1.0 | research | 4 | The durability tiers, why the default answer is no change, what counts as a finding, add/modify/delete/leave, scoping a run, constructing searches, source tiers, primary vs secondary, dating a claim, recording provenance, the fabrication failure mode, thin evidence, SKILL.md anatomy, shared section numbering, the §N → skill annotation rule, cross-document citations that must stay bare, byte discipline, the manifests that mirror an edit, branch and commit conventions, the PR body, the no-change outcome, scope limits for an unattended run |
| [debt-consolidation-ramsey-and-entreleadership](https://github.com/the-vibey-project/vibey/tree/develop/plugins/debt-consolidation-ramsey-and-entreleadership) | 0.1.0 | finance | 6 | The five tools that share the name consolidation and which two reduce what you owe, balance transfers, personal loans and term math, secured and 401(k) options, nonprofit debt management plans, settlement, South Carolina collection law, Chapter 7 vs 13, Dave Ramsey's 7 Baby Steps and the evidence for and against, EntreLeadership and solo-LLC mechanics, decision framework and questions for professionals |
| [design-patterns](https://github.com/the-vibey-project/vibey/tree/develop/plugins/design-patterns) | 0.1.0 | engineering-process | 5 | What a pattern is, the GoF audit, functional & data-oriented alternatives, DI, hexagonal/DDD/microservices, saga/outbox/CQRS/event sourcing, resilience & concurrency, LLM & agentic patterns, over-application anti-patterns |
| [designing-and-building-buildings](https://github.com/the-vibey-project/vibey/tree/develop/plugins/designing-and-building-buildings) | 0.1.0 | construction | 6 | Disciplines & lifecycle, site & ground investigation, brief & programming, planning & entitlement, architectural design, structural systems & load paths, foundations, envelope, air tightness & condensation risk, building services, fire compartmentation & escape, accessibility, thermal comfort & energy modelling, drawings, specs & BIM, codes & permitting, procurement & risk allocation, cost estimating, sequencing & temporary works, materials, quality & inspection, site safety, commissioning & handover, retrofit, why projects fail |
| [desktop-apps-macos-linux](https://github.com/the-vibey-project/vibey/tree/develop/plugins/desktop-apps-macos-linux) | 0.1.0 | frontend | 5 | macOS & Linux architecture, SwiftUI/AppKit, GTK4/Qt6, Electron/Tauri/Flutter, Wayland/X11, native idioms, notarization/Flatpak/Snap, sandboxing |
| [developer-experience](https://github.com/the-vibey-project/vibey/tree/develop/plugins/developer-experience) | 0.1.0 | engineering-process | 9 | Evidence-graded DevEx blueprint: feedback loops, one-command setup, CLI conventions, error messages, API & SDK usability, Diataxis docs, TUI & accessibility, onboarding, AGENTS.md / llms.txt / MCP for agents, device-specific surfaces (VS Code, desktop, iOS, Android, web), non-developer paths, measurement & launch checklist |
| [devsecops-cicd](https://github.com/the-vibey-project/vibey/tree/develop/plugins/devsecops-cicd) | 0.2.0 | devops | 4 | DevSecOps pipelines, Bitbucket/Azure, CI/CD field guide, GitHub/Atlassian |
| [digital-logic-and-firmware-engineering](https://github.com/the-vibey-project/vibey/tree/develop/plugins/digital-logic-and-firmware-engineering) | 0.1.0 | electronics | 5 | Diodes, transistors as switches, MOSFET switching, static CMOS gates & duality, sizing & drive strength, logic families, dynamic/short-circuit/leakage power, standard cells, Boolean algebra, Karnaugh maps & synthesis, muxes, decoders & encoders, ripple-carry vs carry-lookahead, latches & flip-flops, setup/hold/slack & metastability, state machine encoding, clock domain crossing & synchronizers, HDL & synthesis inference, scan chains & DFT, UEFI & RTOS landscape, the boot sequence, root of trust & verified boot, ACPI, interrupts & DMA, firmware security & persistence |
| [diy-kit-dev](https://github.com/the-vibey-project/vibey/tree/develop/plugins/diy-kit-dev) | 0.1.0 | embedded | 5 | Board choice, Raspberry Pi/Arduino/ESP32/Pico lineups, power, electronics fundamentals, sensors & actuators, Arduino/MicroPython/ESP-IDF, soldering & physical build, hardware debugging, home automation, enclosures, prototype→product |
| [dns-domains-and-naming-systems](https://github.com/the-vibey-project/vibey/tree/develop/plugins/dns-domains-and-naming-systems) | 0.2.0 | networking | 6 | What DNS is for, the namespace, recursive vs iterative resolution, record types, zones, delegation & glue, caching, TTL & negative caching, cache poisoning & Kaminsky, amplification & hijacking, DNSSEC & its chain of trust, DoT/DoH/DoQ, modern extensions, zone operations, DNS as critical infrastructure, ICANN & the root, gTLD/ccTLD/brand TLDs, the registry/registrar/registrant model, EPP, grace periods & transfers, WHOIS, RDAP & GDPR, UDRP & URS disputes, registrar lock & hijacking, the aftermarket, ENS, Handshake & Unstoppable Domains assessed, onion & IPFS namespaces |
| [ecommerce-development](https://github.com/the-vibey-project/vibey/tree/develop/plugins/ecommerce-development) | 0.2.0 | commerce | 4 | Payments architecture, auth/capture/settlement, idempotency & webhooks, Stripe/Adyen/PayPal, rails (cards/ACH/SEPA/BNPL/instant), SCA/3DS, fraud & chargebacks, PCI DSS, subscriptions, marketplaces, tax, Shopify/headless, checkout, agentic commerce |
| [economics-accounting-tax](https://github.com/the-vibey-project/vibey/tree/develop/plugins/economics-accounting-tax) | 0.1.0 | finance | 5 | How economics identifies what it claims, elasticity & marginal reasoning, market structure, externalities & public goods, macro aggregates, monetary transmission, debt sustainability, trade & growth, behavioural findings that replicated, double-entry, the three statements, revenue recognition, judgement-heavy areas, ratios, GAAP vs IFRS, audit, deferred tax, entity choice |
| [editors-ide-extension-development](https://github.com/the-vibey-project/vibey/tree/develop/plugins/editors-ide-extension-development) | 0.1.0 | developer-tools | 5 | Choosing an editor honestly, nano, vim's operator/motion grammar, Neovim config, Emacs, VS Code process model & extension host, settings precedence, remote development, LSP, DAP, Tree-sitter, extension anatomy & activation, contribution points, webviews, writing a language server, testing & publishing, gap buffers/piece tables/ropes, rendering & virtualization, indexing, JetBrains platform, terminal UI, editor performance |
| [electrical-engineering](https://github.com/the-vibey-project/vibey/tree/develop/plugins/electrical-engineering) | 0.2.0 | electronics | 5 | Circuit fundamentals, real component parasitics, DC/AC analysis & filters, diodes/BJTs/MOSFETs, op-amps, logic levels & level shifting, power & regulators, return currents & signal integrity, EMC/EMI, PCB design, scopes & probing, datasheets, safety, hardware debugging |
| [electromagnetism-and-electricity](https://github.com/the-vibey-project/vibey/tree/develop/plugins/electromagnetism-and-electricity) | 0.1.0 | physics | 6 | The abstraction ladder, charge & Coulomb's law, fields & Gauss's law, potential & capacitance, dielectrics & breakdown, what current actually is, Ohm's law and its limits, where energy really flows (Poynting), circuit theory validity, AC & impedance, RMS & power factor, magnetic fields, induction, transformers & saturation, hysteresis & core loss, Maxwell's equations, EM waves, transmission lines & matching, magnetism as relativistic electrostatics, band theory, semiconductors, superconductivity, plasma, grounding, shielding & EMC, the physics of electrical safety |
| [embedded-iot-controls](https://github.com/the-vibey-project/vibey/tree/develop/plugins/embedded-iot-controls) | 0.1.0 | embedded | 5 | MCU silicon & peripherals, bare-metal/RTOS/embedded Linux, real-time patterns, OT/PLC/OPC UA, control theory, BLE/Thread/Matter/LoRaWAN/MQTT, OTA & fleet, CRA/IEC 62443, functional safety |
| [engineering-process](https://github.com/the-vibey-project/vibey/tree/develop/plugins/engineering-process) | 0.1.0 | engineering-process | 4 | Requirements, SDLC, process engineering, research methodology |
| [engines-generators-and-fuels](https://github.com/the-vibey-project/vibey/tree/develop/plugins/engines-generators-and-fuels) | 0.1.0 | energy | 7 | The four laws & why enthalpy exists, entropy as energy unavailability, the Carnot ceiling & why efficiency is a materials problem, working-fluid saturation/latent heat/critical point, the Rankine cycle & its five improvements, cut-off & compounding & uniflow, impulse vs reaction turbines, the Euler turbomachine equation, Otto & knock as fuel chemistry, volumetric efficiency, Atkinson/Miller, Diesel & DPF/SCR, Brayton & the back-work ratio, Stirling, combined cycles, Faraday to back-EMF, the four generator types, inverter generators, house sizing & transfer switching & never backfeeding, every fuel with its energy density, nuclear/solar/wind/hydro/geothermal/ORC, HHV vs LHV, stoichiometry, engine anatomy & the five-step rebuild, interference engines, fuel trims, forced induction, materials & manufacturing & tolerances & GD&T, and the six things that kill |
| [entertainment-comedy-drama-storytelling](https://github.com/the-vibey-project/vibey/tree/develop/plugins/entertainment-comedy-drama-storytelling) | 0.2.0 | arts | 5 | Rules vs heuristics vs marketing, what a story is, character & desire, structure models assessed, the scene, conflict & stakes, dialogue & subtext, point of view, theme, exposition, endings, comedy theory, joke mechanics, rule of three & callbacks, status, improv, standup, timing, offence & the audience contract, acting systems, directing, medium differences, editing & rhythm, development & economics |
| [evangelism-apologetics-and-church-planting](https://github.com/the-vibey-project/vibey/tree/develop/plugins/evangelism-apologetics-and-church-planting) | 0.1.0 | religion | 10 | What the persuasion evidence actually supports & what it does not, trust as competence/reliability/care & why most failures are care, the four levels of listening & silence as the most underused, asking before advising, earning the right to be heard, six evangelistic approaches compared, the Roman Road vs the Bridge vs the Four Spiritual Laws vs Creation-Fall-Redemption-Restoration & what each drops, the disclosure test, persuasion vs manipulation vs coercion, power asymmetry & exploited states, altar calls left unruled, the cosmological & teleological & moral & ontological arguments with the objection each actually faces, why the case is cumulative not demonstrative, minimal facts & the criticisms it actually faces, the five alternative explanations tabulated not strengthened, manuscripts & dating & why transmission is not veracity, the logical vs evidential problem of evil, the free will defense read as a defense, soul-making & its limits, four objections answered, presuppositional vs classical vs cumulative-case method, the five-part sermon & four patterns, expository method & the curse of knowledge, delivery & speech anxiety, the six-day rhythm & the one-sentence test, facilitation & deciding how you will decide, wait time & question types, the four-stage discipleship process with fading guidance, learning as a change in long-term memory, six planting models deliberately unranked, the five phases, onboarding as the growth constraint, the tyranny of structurelessness, burnout as a structural problem, the missing stair & safeguarding as law, the founder-to-team transition, and the sixteen-term glossary |
| [exercise-science-physiology](https://github.com/the-vibey-project/vibey/tree/develop/plugins/exercise-science-physiology) | 0.1.0 | health | 6 | Reading claims in a noisy field, muscle structure & fibre types, energy systems, VO2max, endocrine claims, motor unit recruitment, thermoregulation & hydration, overload & specificity, strength vs hypertrophy mechanisms, lactate threshold & polarized training, power, flexibility, recovery & sleep, periodization, volume/intensity/frequency/proximity to failure, concurrent training, sarcopenia, fuelling & energy availability, supplement evidence tiers, RED-S & overtraining, injury & load management, testing |
| [family-and-community-building](https://github.com/the-vibey-project/vibey/tree/develop/plugins/family-and-community-building) | 0.1.0 | social-sciences | 5 | How to read claims in an advocacy-heavy field, attachment, what predicts couple stability, conflict & repair, family systems, life stages, child development, parenting styles evidence, behaviour genetics, discipline, birth order, family structure as contested territory, ACEs & resilience, caregiving, social capital, networks, loneliness evidence, third places, organizing, collective efficacy, program evaluation |
| [flight-software](https://github.com/the-vibey-project/vibey/tree/develop/plugins/flight-software) | 0.1.0 | aerospace | 5 | What makes it different, layered architecture, cFS & F Prime, languages & MISRA/JPL standards, Rust's real status, flight processors, radiation effects in software terms, real-time & RTOS, FDIR & safe modes, time & clocks, CCSDS command/telemetry, in-flight update, GNC, V&V, autonomy, failure cases |
| [food-and-nutrition-science](https://github.com/the-vibey-project/vibey/tree/develop/plugins/food-and-nutrition-science) | 0.2.0 | health | 6 | Why nutrition science is hard, confounding & healthy-user bias, the measurement problem, protein & amino acids, carbohydrates & fibre, fats & the saturated fat evidence, alcohol, vitamins, minerals, supplements, digestion & absorption, energy balance, appetite regulation, the microbiome, food composition & processing, cooking & bioavailability, public health nutrition, allergy vs intolerance, dietary patterns, popular diets assessed, weight regulation & adaptive thermogenesis, disordered eating, life stages, ultra-processed foods, reading a nutrition claim |
| [frontend-design](https://github.com/the-vibey-project/vibey/tree/develop/plugins/frontend-design) | 0.1.0 | frontend | 3 | Graphic/UX/UI design, Next.js patterns, performance optimization |
| [fundamental-physics](https://github.com/the-vibey-project/vibey/tree/develop/plugins/fundamental-physics) | 0.1.0 | physics | 5 | QM postulates & formalism, solved systems, QFT & renormalization, the Standard Model, special & general relativity, black holes & thermodynamics, gravitational waves, FLRW/ΛCDM cosmology, stellar structure, compact objects, dark matter, the measurement problem, QM/GR incompatibility |
| [fundraising-fundamentals](https://github.com/the-vibey-project/vibey/tree/develop/plugins/fundraising-fundamentals) | 0.2.0 | finance | 6 | What fundraising is, the universal structure, narrative, running a process, the capital ladder, priced rounds/notes/SAFEs, dilution & option pool shuffle, liquidation preference & term economics, board control, venture debt, diligence, private valuation, secondaries & exits, IPO mechanics, direct listings & SPACs, public debt, securities exemptions, donor pyramid, grants, campaigns, the overhead myth |
| [game-theory](https://github.com/the-vibey-project/vibey/tree/develop/plugins/game-theory) | 0.1.0 | mathematics | 5 | What rationality assumes, normal & extensive form, dominance, Nash equilibrium & what it is not, the classic games, minimax, subgame perfection, repeated games & the folk theorem, Bayesian games & signalling, bargaining, the core & Shapley value, mechanism design, VCG & revenue equivalence, deferred acceptance, ESS & replicator dynamics, empirical failures |
| [genetics-neuroscience-technical](https://github.com/the-vibey-project/vibey/tree/develop/plugins/genetics-neuroscience-technical) | 0.1.0 | life-sciences | 5 | Central dogma, gene regulation & epigenetics, variants & inheritance, heritability & polygenic scores, CRISPR toolbox, delivery & screens, synthetic biology, neuron biophysics, plasticity, neural coding, circuit architectures, neuromodulation, glia, electrophysiology & optogenetics, stimulation |
| [geoscience](https://github.com/the-vibey-project/vibey/tree/develop/plugins/geoscience) | 0.1.0 | earth-science | 5 | Earth structure & plate tectonics, minerals & the rock cycle, deep time & stratigraphy, folds & faults, earthquake mechanics & seismic waves, magnitude vs intensity, prediction vs forecasting, volcanism, weathering & sediment transport, soils, runoff & flood frequency, Darcy's law & aquifers, ocean circulation, cryosphere, biogeochemical cycles, hazards, geophysical survey |
| [geospatial-software](https://github.com/the-vibey-project/vibey/tree/develop/plugins/geospatial-software) | 0.1.0 | geospatial | 5 | Datums, CRS & the axis-order problem, projections & what each distorts, vector/raster models, file formats, R-trees & geohashes, PostGIS, tiling & vector tiles, rendering & label placement, routing & contraction hierarchies, geocoding, GNSS real accuracy & the altitude trap, spatial statistics & MAUP, remote sensing, location privacy |
| [github-jira-deep-dive](https://github.com/the-vibey-project/vibey/tree/develop/plugins/github-jira-deep-dive) | 0.2.0 | developer-tools | 6 | The tool is not the process, Git's object model & refs, merge vs rebase, reflog & fsck recovery, repos & permissions, pull requests & CODEOWNERS, rulesets & branch protection, Actions, runners & OIDC, code/secret scanning & Dependabot, Projects, REST & GraphQL API, Apps & webhooks, SAML/SCIM/EMU, Jira schemes & screens, team- vs company-managed, workflows & post-functions, JQL, boards, sprints & estimation, automation, permissions & issue security, JSM, config hygiene, integration patterns, DORA & flow metrics |
| [graphics-and-vision](https://github.com/the-vibey-project/vibey/tree/develop/plugins/graphics-and-vision) | 0.1.0 | graphics | 5 | Projective geometry & transforms, rasterization, PBR & BRDFs, ray tracing & the rendering equation, GPU architecture & APIs, real-time techniques, colour & tone mapping, camera calibration, classical CV, epipolar geometry & SfM, deep learning for vision, NeRF & 3D Gaussian splatting, performance |
| [home-valuation](https://github.com/the-vibey-project/vibey/tree/develop/plugins/home-valuation) | 0.1.0 | finance | 7 | Market vs appraised vs assessed value, the three approaches, appraisal/CMA/BPO/AVM compared, UAD 3.6, the NAR settlement & buyer agreements, Clear Cooperation & private listings, months of supply & sale-to-list and how each lies, rates & the marginal buyer, comp selection & the adjustment grid, time adjustments, hedonic regression, honest AVM error, the offer ladder & 30-day timeline, the seller net sheet & pricing by regime, Section 121, climate & insurance risk, cap rate/DSCR/BRRRR, specialty valuations, fraud & fair housing, plus a tested numpy/pandas toolkit |
| [how-cars-work-and-how-mechanics-work](https://github.com/the-vibey-project/vibey/tree/develop/plugins/how-cars-work-and-how-mechanics-work) | 0.1.0 | automotive | 5 | Four-stroke cycle, engine anatomy, air path & turbocharging, port vs direct injection, ignition & knock, closed-loop control, lambda & fuel trims, cooling & lubrication, catalysts/EGR/DPF/SCR, diesel, manual/auto/DCT/CVT transmissions, differentials & AWD, suspension, alignment, brakes & ABS, tyres & wear patterns, 12V & parasitic draw, CAN & automotive Ethernet, ADAS calibration, EV architecture, battery degradation, high-voltage safety, hybrids, corrosion, diagnostic method, OBD-II & mode 6, tools, common misdiagnoses, maintenance intervals & shop economics |
| [hunting-botany-livestock-agriculture](https://github.com/the-vibey-project/vibey/tree/develop/plugins/hunting-botany-livestock-agriculture) | 0.1.0 | agriculture | 5 | Plant structure, C3/C4/CAM photosynthesis, water relations, nutrition, pollination, succession, identification & its hard limit, pathology, weeds, soil, fertility, crop rotation, IPM & resistance, irrigation, breeding, farming systems honestly, ruminant digestion, rations, herd health & biosecurity, grazing, welfare, wildlife management, hunting law/ethics/safety, shot placement, game meat safety |
| [individual-social-philosophy](https://github.com/the-vibey-project/vibey/tree/develop/plugins/individual-social-philosophy) | 0.1.0 | philosophy | 5 | Individual Social Philosophy: a comprehensive micro-sociological and ethical framework for navigating interpersonal life. Grounded in biblical wisdom (Sirach, Proverbs, Gospels), Catholic scholasticism (Aquinas, Aelred of Rievaulx), Eastern Orthodox asceticism (nepsis, diakrisis), and Protestant casuistry (Bonhoeffer, Lewis), integrating game-theoretic trust asymmetry and objective social risk calculation. |
| [investment-strategy-personal-and-business](https://github.com/the-vibey-project/vibey/tree/develop/plugins/investment-strategy-personal-and-business) | 0.1.0 | finance | 6 | What comes before investing, risk & return, compounding, diversification, market efficiency honestly, asset classes, factors out of sample, fee drag, tax concepts, asset allocation, rebalancing, vehicle selection, accumulation, decumulation & sequence-of-returns risk, the behaviour gap, business vs personal investment, NPV & IRR traps, WACC, capital structure, treasury, valuation, raising capital, fraud red flags, alternatives honestly, advisor conflicts & fiduciary limits |
| [it-infrastructure-governance](https://github.com/the-vibey-project/vibey/tree/develop/plugins/it-infrastructure-governance) | 0.1.0 | it-governance | 5 | The layers, virtualization, storage tiers, segmentation, directory & hybrid identity sync, MFA/SSO/federation, RBAC & beyond, privileged access & JIT elevation, joiner-mover-leaver, access certification, segregation of duties, patching, RPO/RTO & restore testing, monitoring, ITSM & change, CMDB, ITIL/COBIT, capacity, vendor risk |
| [linux-server-admin](https://github.com/the-vibey-project/vibey/tree/develop/plugins/linux-server-admin) | 0.1.0 | systems-administration | 5 | Filesystem & file semantics, users/permissions/capabilities, processes & cgroups, systemd units/hardening/timers, LVM & filesystems, networking & diagnosis order, packages, boot, SELinux/AppArmor & SSH, eBPF observability, troubleshooting method, namespaces, config management, backup & recovery |
| [locomotion-and-train-technologies](https://github.com/the-vibey-project/vibey/tree/develop/plugins/locomotion-and-train-technologies) | 0.1.0 | transportation | 6 | Adhesion & rolling resistance, traction & braking limits, the wheel-rail interface, conicity & hunting, gradients, curves & cant, steam mechanism, diesel-electric, AC/DC electric traction, inverter drives & regeneration, battery/hydrogen/bi-mode, track structure & slab track, continuous welded rail & stress-free temperature, switches & crossings, OLE & third rail, block signalling & headway, interlocking, ATP/ETCS/PTC/CBTC, SPADs & fail-safe, bogies, air & blended braking, capacity, freight & axle loads, maintenance, high-speed rail, metro, maglev & hyperloop |
| [logistics-software-optimization](https://github.com/the-vibey-project/vibey/tree/develop/plugins/logistics-software-optimization) | 0.1.0 | operations-research | 5 | Why optimization projects fail, complexity honestly, LP & duality, MIP & branch-and-bound, formulation strength & symmetry breaking, constraint programming, metaheuristics, local search & LNS, bounds & solution quality, shortest path & flow, TSP, vehicle routing with time windows, packing, assignment, scheduling, facility location, inventory & safety stock, forecasting, warehouse ops, last mile, the data layer, stochastic variants, solvers |
| [loving-people-well](https://github.com/the-vibey-project/vibey/tree/develop/plugins/loving-people-well) | 0.1.0 | philosophy | 5 | Backward-induction framework of relational stewardship, presence, cognitive memory, bounded mercy, and radical surrender in Christian ethics |
| [low-code-no-code](https://github.com/the-vibey-project/vibey/tree/develop/plugins/low-code-no-code) | 0.1.0 | low-code | 5 | Taxonomy, Scratch/LEGO/micro:bit, n8n/Zapier/Make/Power Automate, AI app generation, iPaaS, ETL, app builders, RPA, when to write code instead, governance & shadow IT, licensing traps, security, escape hatches |
| [machine-learning](https://github.com/the-vibey-project/vibey/tree/develop/plugins/machine-learning) | 0.1.0 | ai | 4 | Framing, data & leakage, classical ML, deep learning, architectures, PyTorch/JAX, distributed training, fine-tuning/LoRA, evaluation, serving (vLLM/SGLang), MLOps, hardware |
| [making-fabric-clothing-furniture-laundering](https://github.com/the-vibey-project/vibey/tree/develop/plugins/making-fabric-clothing-furniture-laundering) | 0.1.0 | crafts | 5 | Fibre properties, yarn & spinning, weave structures, knit structures, nonwovens & felt, dye classes & colourfastness, drape & hand, grain & bias, pattern drafting & ease, cutting & layout, seams, stitches & finishes, construction order, fitting, needles & thread, hand sewing, wood movement & moisture content, joinery, adhesives & fasteners, oil vs film finishes, upholstery, seating geometry, surfactants & enzymes, fibre-specific care, stain removal by class, drying & storage, mending & moths |
| [manufacturing-mechanical-engineering-for-software-devs](https://github.com/the-vibey-project/vibey/tree/develop/plugins/manufacturing-mechanical-engineering-for-software-devs) | 0.1.0 | manufacturing | 5 | What mechanical engineers actually do, stress, strain & deflection, failure theories & safety factors, fatigue, materials selection, bearings, fasteners, springs & gears, mechanisms & kinematics, tolerances & GD&T, the process families, casting & forming, machining, joining, additive manufacturing, injection moulding & tooling cost, sheet metal, surface treatment, design for manufacture & assembly, metrology & quality, scale economics, CAD/CAE, PLM as version control for atoms, physical supply chain, new product introduction, what transfers to software & what doesn't |
| [maritime-engineering-and-building-ships](https://github.com/the-vibey-project/vibey/tree/develop/plugins/maritime-engineering-and-building-ships) | 0.1.0 | maritime | 6 | The design spiral, buoyancy & hydrostatics, metacentric height & righting arms, free surface effect, damaged stability, hull form, frictional & wave-making resistance, propellers & cavitation, seakeeping, manoeuvring & course stability, longitudinal strength, hogging & sagging, corrosion & cathodic protection, machinery, ship systems, ship types, the shipyard, block build, welding & distortion control, launch, outfitting & trials, naval vessels, class, flag & IMO, SOLAS & MARPOL, small craft, drydock & recycling, why ships are lost |
| [math-science-programming](https://github.com/the-vibey-project/vibey/tree/develop/plugins/math-science-programming) | 0.1.0 | scientific-computing | 5 | Floating point, conditioning & stability, BLAS/LAPACK, MATLAB/NumPy/Julia/R/Fortran, symbolic computation, linear algebra, ODEs/PDEs, optimization, statistics, GPU & parallelism, verification & reproducibility |
| [media-engineering](https://github.com/the-vibey-project/vibey/tree/develop/plugins/media-engineering) | 0.1.0 | media | 5 | Digital media fundamentals, containers & muxing, audio/video codecs, DAWs & plugin formats, colour & timecode, LUFS loudness, transcoding & ABR packaging, HLS/DASH/CMAF/WebRTC/MoQ, DRM, captions, podcast infra & dynamic ad insertion, rights identifiers, AI generation & licensing |
| [medicine-and-pharmacology-fundamentals](https://github.com/the-vibey-project/vibey/tree/develop/plugins/medicine-and-pharmacology-fundamentals) | 0.1.0 | health | 6 | How to read the field, homeostasis, drug targets, pathophysiology, clinical reasoning & diagnostic error, sensitivity, specificity & predictive values, pharmacokinetics & half-life, pharmacodynamics & receptor theory, dose-response & the therapeutic window, CYP450 interactions, inter-individual variability, adverse effects, cardiovascular agents, anti-infectives & resistance pressure, analgesia & opioids, neuro & psychiatric agents, endocrine & metabolic therapy, biologics, oncology, evidence-based medicine, surrogate endpoints & publication bias, drug development & regulation, patient safety, screening & overdiagnosis, clinical ethics |
| [medicine-design-software-development](https://github.com/the-vibey-project/vibey/tree/develop/plugins/medicine-design-software-development) | 0.1.0 | life-sciences | 6 | The discovery pipeline & attrition, targets & modalities, what makes a molecule a drug, SMILES/InChI/fingerprints & graphs, cheminformatics toolkits, data sources & quality, scaffold/temporal splits & leakage, protein structure, structure prediction & confidence scores, docking, molecular dynamics & force fields, free energy methods, QSAR, ADMET & applicability domain, generative models, active learning & the DMTA loop, benchmarks, prospective validation, pipeline engineering, compute, reproducibility, GxP & computer system validation, software as a medical device |
| [microarchitecture-and-memory-systems](https://github.com/the-vibey-project/vibey/tree/develop/plugins/microarchitecture-and-memory-systems) | 0.1.0 | hardware | 6 | Architecture vs microarchitecture, pipelining & hazards, out-of-order execution, register renaming & the ROB, branch prediction & misprediction cost, SIMD, cache associativity & replacement, MESI coherence, memory consistency & reordering, TLBs & page-table walks, prefetching, GPU warps, occupancy & divergence, memory coalescing, NPUs & systolic arrays, FP8 & block-scaled formats, DRAM banks, timings & refresh, memory controllers, CXL & HBM, DVFS, speculative execution attacks & Rowhammer, ISA design, simulation, performance counters, roofline, specialization |
| [military-science-and-national-defence](https://github.com/the-vibey-project/vibey/tree/develop/plugins/military-science-and-national-defence) | 0.1.0 | defence | 6 | What military science is, Clausewitz — trinity, friction & the culminating point, Sun Tzu & other traditions, Mahan, Corbett, Douhet & Warden, the levels of war, principles & their limits, manoeuvre vs attrition & the OODA loop, deterrence & credibility, nuclear strategy & second-strike, escalation ladders, alliances & burden-sharing, grand strategy, force structure & readiness, logistics & sustainment, doctrine & institutional learning, the intelligence cycle, command and control, procurement cost growth, unmanned systems, cyber & space, information operations, irregular warfare, total defence & resilience, civil-military relations, the law of armed conflict |
| [military-space-rockets-and-fusion](https://github.com/the-vibey-project/vibey/tree/develop/plugins/military-space-rockets-and-fusion) | 0.1.0 | aerospace | 12 | Why military science is not a science in the physics sense, the three organizing ideas, Clausewitz's trinity & friction & centre of gravity & the culminating point, defence as the stronger form, Sun Tzu & Jomini & Soviet operational art, Mahan vs Corbett, air power against the bombing surveys, the three levels of war & why tactical success does not aggregate, the principles as contradictory heuristics, manoeuvre vs attrition, OODA with ORIENT restored, mission command, deterrence by punishment vs denial, the measurement problem, survivability & the triad, deterrence working being compatible with having been lucky, Kahn's escalation thresholds & off-ramps, alliances & burden sharing, grand strategy, the readiness/modernization/size trilemma, logistics & the industrial base, the doctrine paradox, intelligence failing analytically, procurement's monopsony, counter-UAS cost-per-engagement, cyber & Kessler syndrome, information operations, irregular warfare, total defence, and the law of armed conflict with proportionality stated correctly; Tsiolkovsky & staging & the structural coefficient, v_e ∝ √(T_c/M_w) & fuel-rich running, the c*/C_F factorization, flow separation & the Summerfield criterion, L\* & injectors, engine cycles & the expander ceiling, throat heat flux & Bartz, propellants & density impulse, vis-viva & the semi-major axis, Hohmann & plane change & launch latitude, the Oberth effect, J₂ & sun-synchronous & Molniya, the ascent Δv budget, max-Q & q·α, buckling knockdown & balloon tanks, POGO & slosh & notch filters, lossless convexification, reentry as compression & Sutton-Graves & the ±1° corridor, normalization of deviance; the design cascade, porkchop plots & gravity assists, the 1/r² partition, RTGs, the T⁴ radiator numbers, link budgets & light-time, Delta-DOR, safe mode & fault protection as its own hazard, wheel saturation, the Mars EDL squeeze & its one-tonne ceiling, the career dose a Mars mission exceeds, SANS, ECLSS closure & MOXIE, margins & the named failures; the binding energy curve, the Coulomb barrier & 10–15 keV, why D-T wins despite an 80% neutron share, the Lawson triple product, tokamaks vs stellarators, disruptions & ELMs & divertor load, Rayleigh-Taylor & repetition rate, tritium breeding, 14 MeV damage with no qualified material, HTS magnets & B⁴, and Q_scientific vs Q_engineering with NIF measured against laser energy at the target; orbit regimes, flight software you cannot patch your way out of, FDIR & isolation, CCSDS, Voyager patched 46 years on, instruments, planetary protection & COSPAR Category IV; Mars at 610 Pa & 3.71 m/s², the lost dynamo, dust storms cutting irradiance 97%, perchlorates, the mine-to-methalox ISRU chain & 1–2 MWe, the 26-month window & the 1–1.5 tonne parachute ceiling, habitats & walk-back range, food as the largest unclosed loop; and terraforming with the Armstrong limit & three thresholds, super-greenhouse gases as the only plausible gas source, both the optimistic and conservative timelines, the unsolved magnetic field and oxygen problems, paraterraforming, the ethics of deliberate contamination, and Venus |
| [mobile-development](https://github.com/the-vibey-project/vibey/tree/develop/plugins/mobile-development) | 0.1.0 | frontend | 5 | React Native New Architecture, native iOS/Android, mobile UI/UX & patterns, Azure hosting/Intune/CI-CD, mobile security & MFA |
| [money-on-the-internet](https://github.com/the-vibey-project/vibey/tree/develop/plugins/money-on-the-internet) | 0.1.0 | finance | 7 | Bitcoin, Ethereum, Monero, PayPal & Stripe positioned on finality/censorship/programmability/privacy/cost, UTXO vs account models, policy vs consensus, fee estimation & RBF, wallets/multisig/PSBT/miniscript, Lightning, the EVM, proof of stake, gas & transaction types, Solidity & Foundry, DeFi/L2s/MEV, ring signatures & stealth addresses & RingCT, view keys & FCMP++, the PaymentIntent lifecycle, idempotency & webhooks, PCI scope, Connect/Billing/Radar/Terminal, merchant-of-record, decision heuristics and the four patterns that transfer across every rail |
| [music-theory-fundamentals](https://github.com/the-vibey-project/vibey/tree/develop/plugins/music-theory-fundamentals) | 0.1.0 | arts | 5 | Acoustic fact vs perceptual finding vs stylistic convention, the harmonic series, consonance & critical bands, tuning & temperament, intervals & notation, scales & modes, meter & syncopation, timbre, chords & voicing, functional harmony, cadence & phrase, modulation & mixture, counterpoint, form, Schenkerian & set-theoretic analysis, jazz harmony, popular music, non-Western systems, meaning |
| [nanotechnology](https://github.com/the-vibey-project/vibey/tree/develop/plugins/nanotechnology) | 0.1.0 | emerging-tech | 5 | Surface-to-volume & which forces dominate, quantum confinement & tunnelling, lithography & EUV, self-assembly, what a 2nm node actually means, FinFET→GAA, electron microscopy & scanning probe, carbon & 2D materials, DNA origami, nanomedicine, DFT & ML interatomic potentials, nanoparticle safety |
| [negotiation-and-conflict-resolution](https://github.com/the-vibey-project/vibey/tree/develop/plugins/negotiation-and-conflict-resolution) | 0.1.0 | communication | 6 | Two framings, distributive vs integrative bargaining, BATNA, reservation value & ZOPA, interests vs positions, preparation, first offers & anchoring, concession patterns, creating value through trades, the negotiator's dilemma, closing & commitment, biases & the fixed-pie assumption, emotion, fairness norms & standards, trust & reputation, hard tactics & responses, multiparty negotiation & coalitions, agents, teams & mandate, culture, power asymmetry, written & remote negotiation, conflict analysis & escalation, mediation, the ADR spectrum, facilitation & dialogue, workplace conflict, reconciliation, ethics |
| [network-engineering](https://github.com/the-vibey-project/vibey/tree/develop/plugins/network-engineering) | 0.1.0 | cloud-infrastructure | 2 | Network fundamentals, modern stack (eBPF, Cilium, AKS) |
| [neurodiversity-at-work](https://github.com/the-vibey-project/vibey/tree/develop/plugins/neurodiversity-at-work) | 0.1.0 | social-sciences | 2 | Autistic burnout, masking & the double empathy problem, a low-ambiguity script library (stating & asking preferences, clarifying instructions, focus, meetings, feedback, disagreement & repair, deadlines, change, capacity signals), the How I Work one-pager, a weekly burnout self-check, the evidence on disclosure, JAN's accommodation menu, the US ADA interactive process, a staged disclosure ladder, accommodation letters & interview accommodations; educational, not medical or legal advice |
| [newtonian-mechanics](https://github.com/the-vibey-project/vibey/tree/develop/plugins/newtonian-mechanics) | 0.1.0 | physics | 5 | Kinematics, Newton's laws & the misconceptions they generate, free-body diagrams, friction & drag models, work-energy & why conservation runs deeper, momentum & collisions, rotation & the inertia tensor, gyroscopes, resonance, orbits, Coriolis frames, Lagrangian & Hamiltonian, chaos, symplectic integration |
| [nuclear-physics](https://github.com/the-vibey-project/vibey/tree/develop/plugins/nuclear-physics) | 0.1.0 | physics | 5 | Nuclear structure & the binding energy curve, decay modes & kinetics, cross sections & resonances, dose quantities, fission physics, criticality & moderation, delayed neutrons, reactivity feedback, reactor types, fuel cycle & waste, defence in depth & decay heat, fusion & the Lawson criterion, magnetic & inertial confinement, detection |
| [okta-api-reference](https://github.com/the-vibey-project/vibey/tree/develop/plugins/okta-api-reference) | 0.1.0 | cloud-infrastructure | 3 | Okta core Management API & Python SDK, Identity Governance (OIG) API surface, MCP server landscape for Okta core and IGA automation |
| [okta-workflows](https://github.com/the-vibey-project/vibey/tree/develop/plugins/okta-workflows) | 0.1.0 | cloud-infrastructure | 9 | Okta Workflows field guide for identity source-of-truth → Okta sync: branching, loops, Tables, hooks/streaming, Okta & Entra connectors, execution limits, error handling, flopack deployment — quirks, caps & verified workarounds |
| [organic-chemistry-and-plastics-engineering](https://github.com/the-vibey-project/vibey/tree/develop/plugins/organic-chemistry-and-plastics-engineering) | 0.1.0 | chemistry | 6 | Why carbon, bonding & hybridization, functional groups, chirality & enantiomers, pKa reasoning, arrow pushing & mechanisms, reaction classes, aromaticity, kinetic vs thermodynamic control, NMR/IR/MS characterization, retrosynthesis, green chemistry, what makes a polymer, polymerization routes, molecular weight distributions, Tg, crystallinity & morphology, viscoelasticity & creep, commodity plastics, engineering polymers, plasticizers & flame retardants, elastomers & composites, extrusion & injection moulding, environmental stress cracking, recycling honestly, bioplastics honestly, food contact & migration |
| [os-development-kernel-shell](https://github.com/the-vibey-project/vibey/tree/develop/plugins/os-development-kernel-shell) | 0.1.0 | systems-programming | 5 | Kernel architecture, kernel C/Rust, concurrency, syscalls/ABI, eBPF, boot & init, containers, debugging/tracing, hardening, shell semantics, defensive scripting |
| [package-manager-development](https://github.com/the-vibey-project/vibey/tree/develop/plugins/package-manager-development) | 0.1.0 | systems-programming | 5 | Versioning, manifests, resolvers (PubGrub/SAT/MVS), lockfiles, registries, install layouts, publishing/OIDC/Sigstore, supply chain, workspaces, ecosystem comparison |
| [patents-trademarks-copyrights](https://github.com/the-vibey-project/vibey/tree/develop/plugins/patents-trademarks-copyrights) | 0.1.0 | business | 7 | Which right protects what and what to file first, trademark clearance, application, office actions and maintenance, the copyright Registration Portal and software deposits, DMCA and the CCB, patent documentation, search, provisional and utility filing, the Section 101 reality check and the disclosure trap, ownership and assignments, open source and AI-assisted code, trade secrets, enforcement costs, budgets, deadlines, scams, free help |
| [pedagogy-and-the-study-of-learning](https://github.com/the-vibey-project/vibey/tree/develop/plugins/pedagogy-and-the-study-of-learning) | 0.2.0 | education | 5 | The reliability gradient, memory architecture & working memory limits, cognitive load theory, spacing, retrieval practice & interleaving, schemas & expertise, motivation, metacognition & the illusion of fluency, explicit instruction vs discovery, worked examples & expertise reversal, explaining & modelling, questioning, feedback, assessment, phonics & reading instruction, mathematics instruction, curriculum sequencing, classroom routines, differentiation, higher education, adult learning, edtech, effect sizes & meta-analysis limits, zombie ideas, teacher expertise |
| [penetration-testing](https://github.com/the-vibey-project/vibey/tree/develop/plugins/penetration-testing) | 0.1.0 | security | 4 | Authorization & law (CFAA, RoE, bug bounty), scoping, methodology (PTES/WSTG/NIST 800-115/ATT&CK), recon, web/network/AD/cloud/API/mobile/wireless/OT testing, social engineering, red/purple teaming, AI-system testing, reporting, disclosure & certs |
| [physical-security-self-defense-and-firearms](https://github.com/the-vibey-project/vibey/tree/develop/plugins/physical-security-self-defense-and-firearms) | 0.1.0 | security | 8 | Why alcohol, tobacco, firearms and cannabis share one reference & why the answer is lopsided, the source's limits carried into every skill (not legal or medical advice, no dosing, no substitute for training), STRONG/MODERATE/WEAK/CONTESTED grades & LAW-2026 dating kept on every claim, risk as threat x vulnerability x consequence & the known-person majority, most gun deaths are suicides, the Saltzer-Schroeder principles for doors & people, fail-safe vs fail-secure & free egress, deter/detect/delay/deny/respond/recover & time as the currency, CPTED & the CCTV and lighting evidence, what burglars say & how far to trust it, life safety first, the frame not the lock, alarms you actually arm, cameras as an information-security system, safe rooms & safe ratings, red-teaming your own home, tailgating & cloned badges & authorized testing, the pathway to violence & BTAM, Run-Hide-Fight, DV & stalking safety planning, tracker & data-broker countermeasures, children & secure storage, the self-defense hierarchy & de-escalation, the EAAA trial, pressure-tested martial arts, pepper spray & CEWs, Stop the Bleed & the tourniquet evidence, firearms treated conceptually and for safety, no knockdown power, the four rules, storage & the honest risk ledger, the contested DGU numbers vs the suicide evidence, temporary off-site storage in a crisis, the home-defense plan & the aftermath, § 922(g) & Hemani & the NFA litigation, South Carolina's permitless carry & the Protection of Persons and Property Act, cannabis & alcohol & nicotine on mechanism/medicine/harms/law, the Surgeon General's alcohol advisory vs the 2026 guidelines, intoxication & the reasonable-person standard, the self-medication problem, a personal security plan & spending priorities, the contested questions on both sides, crisis lines & the glossary, and five source pointer errors flagged in place |
| [political-science-human-systems-governance](https://github.com/the-vibey-project/vibey/tree/develop/plugins/political-science-human-systems-governance) | 0.1.0 | social-sciences | 6 | What the field can and cannot establish, power, authority & legitimacy, the state, theory traditions, collective action & free riding, the commons & Ostrom's correction, Arrow & Gibbard-Satterthwaite, voting systems, constitutional design, proportional vs majoritarian effects, presidential vs parliamentary, federalism, judicial review, bureaucracy & principal-agent problems, parties, voter behaviour, polling & measurement error, polarization, democratization & backsliding, state capacity, corruption, IR theory, conflict & cooperation, the policy process, the field's replication problems |
| [power-engineering](https://github.com/the-vibey-project/vibey/tree/develop/plugins/power-engineering) | 0.1.0 | energy | 5 | Real vs reactive power, three-phase, per-unit, frequency as the balance signal, generation, transmission & distribution, power flow & state estimation, fault analysis, protection & relaying, SCADA/EMS/DMS, DNP3 & IEC 61850, grid-forming inverters & the inertia problem, storage, markets, OT security, datacenter power |
| [private-chat-engines](https://github.com/the-vibey-project/vibey/tree/develop/plugins/private-chat-engines) | 0.1.0 | security | 6 | Threat models & the messaging landscape, federated vs proprietary, the Signal Protocol (X3DH, Double Ratchet, Sealed Sender), MLS for groups, Telegram & MTProto, Matrix's Olm/Megolm & Element, iMessage, WebRTC for voice & video, metadata reduction, push delivery, backups, and builder & operator playbooks for designing your own private chat system |
| [programming-language-development](https://github.com/the-vibey-project/vibey/tree/develop/plugins/programming-language-development) | 0.1.0 | systems-programming | 5 | Language design, parsing, type systems, IRs (SSA/CPS/MLIR), optimization, backends (LLVM/Cranelift/Wasm), runtimes & GC, interpreters/JITs, diagnostics, IDE support, evolution |
| [psychology-sociology-cultural-sciences](https://github.com/the-vibey-project/vibey/tree/develop/plugins/psychology-sociology-cultural-sciences) | 0.2.0 | social-sciences | 6 | The epistemic situation after replication, the reliability gradient, how to read a claim, perception & attention, memory & eyewitness reliability, conditioning, reasoning & which biases replicated, emotion, development, trait models, motivation, social psychology & what survived scrutiny, clinical outcome evidence, intelligence, neurodiversity, sociological theory, stratification, networks, institutions, deviance, secularization, ethnography, the WEIRD problem, twice-exceptional adults (giftedness definitions, IQ scatter & the GAI, masking & missed diagnosis, overexcitabilities, perfectionism & burnout) |
| [quality-engineering](https://github.com/the-vibey-project/vibey/tree/develop/plugins/quality-engineering) | 0.3.0 | engineering-process | 3 | Python testing, test strategy, debugging & observability |
| [quantum-computing](https://github.com/the-vibey-project/vibey/tree/develop/plugins/quantum-computing) | 0.1.0 | emerging-tech | 5 | Foundations, capabilities & limits, algorithm canon, NISQ noise, error correction, hardware modalities, Qiskit/Cirq/PennyLane/CUDA-Q, resource estimation, advantage claims, PQC migration |
| [quantum-cryptography-and-quantum-internet](https://github.com/the-vibey-project/vibey/tree/develop/plugins/quantum-cryptography-and-quantum-internet) | 0.1.0 | emerging-tech | 6 | Why QKD and post-quantum cryptography are different problems, qubits & measurement, no-cloning, entanglement & Bell inequalities, channel loss, BB84, entanglement-based QKD, continuous-variable QKD, sifting, error correction & privacy amplification, what unconditional security actually claims, detector blinding & side-channel attacks, device-independent & MDI-QKD, the trusted-node problem, quantum repeaters, quantum memory, entanglement swapping, satellite QKD, the quantum internet roadmap, the official agency position, QRNG, the quantum computing threat, choosing |
| [radio-technology-for-software-devs](https://github.com/the-vibey-project/vibey/tree/develop/plugins/radio-technology-for-software-devs) | 0.1.0 | wireless | 6 | Why wireless breaks software intuitions, spectrum & bands, the link budget, range/rate/power, antennas & polarization, multipath & fading, noise floor, modulation, Shannon's limit, spread spectrum, OFDM, coding & retransmission, multiple access, SDR & IQ sampling, DSP essentials, Wi-Fi generations, BLE throughput reality, LPWAN & cellular IoT, Thread & Matter, GNSS, regulatory limits, RF security, debugging RF from software |
| [refrigeration-ac-climate-control-food-water](https://github.com/the-vibey-project/vibey/tree/develop/plugins/refrigeration-ac-climate-control-food-water) | 0.1.0 | building-systems | 5 | Vapour-compression cycle in practice, compressors & metering devices, refrigerant properties, safety classes & GWP, charge, evacuation & leaks, superheat & subcooling diagnosis, absorption/thermoelectric/evaporative, load calculation, duct sizing & static pressure, humidity & sensible vs latent, ventilation & IAQ, heat pumps & defrost, controls, envelope, spoilage mechanisms, the chain as a system, temperature limits & the danger zone, chilling & freezing rate, controlled atmosphere, transport refrigeration, data loggers & mean kinetic temperature, pharma cold chain, drying/curing/fermentation & water activity, water storage & treatment |
| [reporting-and-dashboards](https://github.com/the-vibey-project/vibey/tree/develop/plugins/reporting-and-dashboards) | 0.1.0 | data-engineering | 5 | Analytics architecture, facts/dimensions/grain, fan-out & the chasm trap, additivity, why distinct counts don't decompose, metric definition drift, the semantic layer, time zones & fiscal calendars, late-arriving data, query performance, caching & staleness, dashboard design, chart selection, alerting, row-level security, embedded analytics, testing |
| [research-deep-dives](https://github.com/the-vibey-project/vibey/tree/develop/plugins/research-deep-dives) | 0.1.0 | research | 18 | Source-cited deep dives across agriculture, operating systems, cognition, civilization, politics, science, technology, storytelling, and integrated systems. |
| [resource-extraction-mining-and-oil](https://github.com/the-vibey-project/vibey/tree/develop/plugins/resource-extraction-mining-and-oil) | 0.1.0 | resources | 6 | Grade & tonnage, ore as an economic category, how deposits form, exploration, resources vs reserves & reporting codes, open pit design & stripping ratio, underground methods, drilling & blasting, comminution energy, flotation & separation, pyro- and hydrometallurgy, gold & cyanidation, tailings dam failure modes, acid mine drainage, petroleum geology, seismic exploration, mud systems & casing, well control & blowouts, hydraulic fracturing, decline curves, offshore, refining, coal, cost curves, safety, closure & legacy liabilities, social licence & artisanal mining |
| [roads-bridges-and-public-infrastructure](https://github.com/the-vibey-project/vibey/tree/develop/plugins/roads-bridges-and-public-infrastructure) | 0.1.0 | construction | 6 | Infrastructure as a system, geometric design, sight distance & design speed, pavement & the fourth-power law, earthworks, geotechnics & drainage, traffic capacity & level of service, intersections, interchanges & roundabouts, the Safe System approach & survivable impact speeds, construction & work zones, bridge types & structural logic, loads & load rating, bearings, joints & details, scour, fatigue & fracture-critical members, vessel collision, inspection & condition rating, water supply & lead service lines, wastewater & combined sewer overflows, transit, ports, rail & airports, utility coordination, procurement, optimism bias & reference-class forecasting, asset management, fuel taxes, tolling & road pricing, environmental review, climate resilience, induced demand, the distributional legacy |
| [robotics-software](https://github.com/the-vibey-project/vibey/tree/develop/plugins/robotics-software) | 0.1.0 | robotics | 5 | Robot stack, ROS 2 & DDS, perception & sensor fusion, state estimation & SLAM, motion planning, PID→MPC & whole-body control, manipulation, RL/imitation/VLA models, sim-to-real, real-time & safety, ISO 10218:2025, DO-178C |
| [rocket-science](https://github.com/the-vibey-project/vibey/tree/develop/plugins/rocket-science) | 0.1.0 | aerospace | 5 | Rocket equation & staging, nozzle thermodynamics & isentropic flow, combustion chamber & c*, turbomachinery & engine cycles, regenerative cooling, propellants, orbital mechanics & patched conics, ascent trajectory, aero loads, tank structures, guidance & TVC, reentry heating, failure physics |
| [security-first-dev](https://github.com/the-vibey-project/vibey/tree/develop/plugins/security-first-dev) | 0.1.0 | security | 3 | Security-First Scrum, codebase modernization, cybersecurity implementation |
| [security-principles](https://github.com/the-vibey-project/vibey/tree/develop/plugins/security-principles) | 0.3.0 | security | 5 | Cybersecurity principles, threat modeling, AI-era security, AI safety, confidential AI inference (TEEs, GPU confidential computing, RATS attestation, Oblivious HTTP, transparency logs) |
| [semiconductors-and-chip-manufacturing](https://github.com/the-vibey-project/vibey/tree/develop/plugins/semiconductors-and-chip-manufacturing) | 0.1.0 | electronics | 6 | The abstraction stack, carriers & doping, junctions & contacts, the MOSFET, what Dennard scaling ending actually meant, FinFET & gate-all-around, interconnect delay, memory cells, sand to wafer, cleanroom contamination control, immersion & EUV lithography, multiple patterning, CVD/ALD/PVD, etch selectivity, implant & anneal, CMP, process integration, yield models & defect density, metrology, wafer sort & burn-in, 2.5D/3D & chiplets, PCB fabrication, reflow & solder defects, reliability acceleration models, RTL to GDSII, mask set economics, supply chain concentration |
| [signal-processing](https://github.com/the-vibey-project/vibey/tree/develop/plugins/signal-processing) | 0.1.0 | scientific-computing | 5 | Sampling & aliasing, quantization, FFT & windowing traps, FIR/IIR filter design, convolution, multirate, adaptive filtering, spectral analysis, audio & speech, RF/SDR, images & video, fixed-point & real-time, classical vs. learned |
| [smart-tv-app-development](https://github.com/the-vibey-project/vibey/tree/develop/plugins/smart-tv-app-development) | 0.1.0 | frontend | 4 | Roku/Tizen/webOS/Android TV/Fire OS/tvOS, 10-foot UI, focus & remote input, HLS/DASH playback, DRM, constrained-device performance, deep linking, CTV ads, certification |
| [social-media-engineering](https://github.com/the-vibey-project/vibey/tree/develop/plugins/social-media-engineering) | 0.1.0 | social | 5 | Platform APIs & pricing shocks, ActivityPub & AT Protocol, feed/timeline fan-out, social graphs, ranking, notifications, moderation at scale, spam & abuse, DSA/OSA/age assurance, media handling, experimentation, privacy & deletion, developer presence |
| [software-architecture](https://github.com/the-vibey-project/vibey/tree/develop/plugins/software-architecture) | 0.2.0 | engineering-process | 3 | Production architecture, architecture patterns, software design |
| [space-exploration](https://github.com/the-vibey-project/vibey/tree/develop/plugins/space-exploration) | 0.2.0 | aerospace | 5 | Mission architecture & the mass cascade, trajectory design, power & thermal, link budgets & light-time, deep space navigation & autonomy, attitude control & electric propulsion, EDL & surface ops, human physiology limits, ECLSS & ISRU, radiation shielding, instruments, planetary protection, margins |
| [speaking-influence-and-community](https://github.com/the-vibey-project/vibey/tree/develop/plugins/speaking-influence-and-community) | 0.1.0 | communication | 6 | What the field actually knows, speech anxiety interventions, audience & purpose, structure, openings & closings, language for the ear, delivery, visual aids & the slide evidence, Q&A & hostility, formats, deliberate practice, listening, rapport & trust, difficult conversations, negotiation & BATNA, feedback, conflict, what actually persuades & which classic findings replicated, the ethics of influence, group size & norms, building a community, facilitation, organizing & mobilizing, volunteer burnout, community conflict & moderation, communication difference |
| [survival-skills](https://github.com/the-vibey-project/vibey/tree/develop/plugins/survival-skills) | 0.1.0 | survival | 6 | What actually kills people, survival psychology & panic, priority ordering, thermoregulation & shelter, hypothermia timelines, water & treatment, fire, why food is last, navigation when lost, signalling & what SAR looks for, field medical priorities, heat illness, animals in proportion, cold, desert, tropical, maritime & cold-water shock, urban disaster, preventive planning & trip plans, kit that earns its weight, vehicle & home, practising, myths that kill |
| [theory-of-computation](https://github.com/the-vibey-project/vibey/tree/develop/plugins/theory-of-computation) | 0.1.0 | computer-science | 5 | Automata & the Chomsky hierarchy, regex & ReDoS, parsing & grammar classes, halting & Rice's theorem, complexity classes, NP-hardness escape hatches, SAT/SMT, fine-grained complexity, space & streaming, FLP/CAP, Curry–Howard, randomization |
| [thermodynamics-fluid-mechanics](https://github.com/the-vibey-project/vibey/tree/develop/plugins/thermodynamics-fluid-mechanics) | 0.1.0 | physics | 6 | Systems & properties, zeroth & first laws, second law & entropy, Maxwell relations, equations of state & compressibility, phase behaviour & quality, Rankine/Brayton/Otto/Diesel cycles, refrigeration & COP, exergy & second-law efficiency, combustion & adiabatic flame temperature, psychrometrics, viscosity, fluid statics & buoyancy, the control volume, Bernoulli & the lift myth, Navier-Stokes, boundary layers & separation, Buckingham Pi, friction factors & the Moody chart, drag & lift coefficients, turbulence, choking & shocks, turbomachinery, conduction & fins, Nusselt correlations, radiation & view factors, LMTD & effectiveness-NTU, boiling, CFD practice |
| [tor-and-onion-networks](https://github.com/the-vibey-project/vibey/tree/develop/plugins/tor-and-onion-networks) | 0.1.0 | security | 8 | What Tor promises and what it deliberately does not, cells & channels & the telescoping circuit handshake, ntor & ntor-v3, SENDME flow control & Conflux, relays & flags & the directory authorities, the hourly consensus & bandwidth weights, guards & path restrictions & happy families, v3 onion services end to end, blinded descriptor keys, introduction & rendezvous points, vanguards & proof-of-work & Onionbalance, bridges & pluggable transports, obfs4/Snowflake/WebTunnel/Conjure, the attack literature, running relays & bridges & exits, and building your own private anonymity network |
| [trading-mechanics](https://github.com/the-vibey-project/vibey/tree/develop/plugins/trading-mechanics) | 0.1.0 | finance | 5 | What the retail outcome literature shows, order books & price formation, order types & slippage, asset classes, options/futures & the Greeks, technical analysis assessed honestly, factor approaches after costs, swing & day trading constraints, real vs apparent arbitrage, forex leverage & carry, AMMs/impermanent loss/MEV, position sizing & ruin, backtesting pitfalls, psychology & harm — mechanics, not advice |
| [trip-planning-and-travel-strategies](https://github.com/the-vibey-project/vibey/tree/develop/plugins/trip-planning-and-travel-strategies) | 0.2.0 | travel | 6 | Trip type & purpose, choosing a destination, constraints-first planning, seasonality, budgeting, how airfare pricing actually works, fare buckets & advance purchase, flight routing & minimum connection times, points & miles honestly, accommodation, ground transport, booking order & optionality, passport validity & visas, travel insurance exclusions, health, safety in proportion, money abroad & fees, itinerary pacing, packing, jet lag, eSIMs & offline navigation, language & culture, food & water, group travel, long-term travel, handling disruption & passenger rights |
| [ui-ux-design-principles](https://github.com/the-vibey-project/vibey/tree/develop/plugins/ui-ux-design-principles) | 0.1.0 | frontend | 5 | Perception & cognition, heuristics, IA & navigation, interaction per form factor, layout, visual design, design tokens, HIG/Material/Fluent, WCAG 2.2/EAA/APCA, UX writing, research, dark patterns, AI-era UI |
| [vibey](https://github.com/the-vibey-project/vibey/tree/develop/plugins/vibey) | 0.1.0 | developer-tools | 1 | Drive vibey from Claude Code, Codex, Cursor, VS Code or any MCP chat client: MCP server wiring (`vibey mcp`) and the host-driven operator workflow skill |
| [vibey-bootstrap](https://github.com/the-vibey-project/vibey/tree/develop/plugins/vibey-bootstrap) | 0.3.0 | cloud-infrastructure | 4 | The [vibey-bootstrap](https://github.com/the-vibey-project/vibey/tree/develop/src/vibey/infrastructure/bootstrap) library (formerly `azure-bootstrap`; its API history is labelled v1 to v4, and it now ships inside `vibey-engine`): 4-phase bootstrap, v2 primitives, ten logging transports, subpackages, v3 DB/email/HTTP/AKS/governance/scaffold, TypeScript integration |
| [vibey-gh-development](https://github.com/the-vibey-project/vibey/tree/develop/plugins/vibey-gh-development) | 1.0.0 | development | 2 | Architecture, implementation, testing, and dependency policy |
| [vibey-gh-documentation](https://github.com/the-vibey-project/vibey/tree/develop/plugins/vibey-gh-documentation) | 1.0.0 | documentation | 2 | Comprehensive FOSS, API, SEO, crawler, and LLM documentation maintenance |
| [vibey-gh-pr-automation](https://github.com/the-vibey-project/vibey/tree/develop/plugins/vibey-gh-pr-automation) | 1.0.0 | productivity | 2 | Exact-head PR review, repair, conflict resolution, and merge-train operations |
| [vibey-gh-release-security](https://github.com/the-vibey-project/vibey/tree/develop/plugins/vibey-gh-release-security) | 1.0.0 | security | 2 | Safe releases, provenance, publishing, branch protection, and incident response |
| [video-game-development](https://github.com/the-vibey-project/vibey/tree/develop/plugins/video-game-development) | 0.1.0 | game-development | 5 | Engines, game loop, ECS, rendering, physics, animation, audio, gameplay AI, netcode (rollback/prediction), pipelines, frame budgets, game feel, shipping, production & business |
| [vr-ar-development](https://github.com/the-vibey-project/vibey/tree/develop/plugins/vr-ar-development) | 0.1.0 | xr | 5 | Motion-to-photon latency, cybersickness, vergence-accommodation conflict, presence, displays & optics, inside-out tracking, stereo rendering & reprojection, foveated rendering, hand tracking & locomotion, AR planes/meshing/anchors, OpenXR & WebXR, spatial audio, comfort & accessibility, 3D UX, frame budgeting |
| [weather-science](https://github.com/the-vibey-project/vibey/tree/develop/plugins/weather-science) | 0.2.0 | earth-science | 5 | Atmospheric structure, the energy budget, lapse rates & CAPE, moisture & cloud formation, geostrophic balance, thermal wind & vorticity, general circulation & jets, fronts & baroclinic instability, supercells & tornadoes, tropical cyclones, boundary layer, observation networks, NWP & data assimilation, ensembles, verification, predictability limits, ML forecasting |
| [web-browser-development](https://github.com/the-vibey-project/vibey/tree/develop/plugins/web-browser-development) | 0.1.0 | systems-programming | 5 | Engine landscape, process model & sandboxing, networking, HTML/DOM, CSS, layout/paint/compositing, JS integration, security model, privacy, extensions, standards & interop |
| [web-scraping](https://github.com/the-vibey-project/vibey/tree/develop/plugins/web-scraping) | 0.1.0 | data-engineering | 5 | CFAA & the hiQ line, contract/ToS exposure, DMCA §1201, copyright & GDPR, EU AI Act, robots.txt & the crawl-permission layer, tool ladder (requests/curl_cffi/Scrapy/Playwright), parsing, bot detection, scale & data quality, AI/RAG corpora, running a site |
| [wellbeing-purpose-and-drive](https://github.com/the-vibey-project/vibey/tree/develop/plugins/wellbeing-purpose-and-drive) | 0.1.0 | social-sciences | 6 | Hedonic & eudaimonic traditions, measurement problems, adaptation & the set point, what the money research shows, the replication problem, what actually holds up, relationships as the strongest correlate, sleep, movement & the physical substrate, time & attention, self-determination theory, intrinsic motivation & reward undermining, goal-setting evidence, habits & realistic formation times, willpower & the ego-depletion collapse, flow, procrastination as emotion regulation, how meaning & happiness come apart, sources of meaning, work, vocation & calling, post-traumatic growth honestly, finitude, intervention effect sizes, burnout's structural causes, self-compassion, the limits, the industry critique |
| [wireless-technologies-and-rf-engineering](https://github.com/the-vibey-project/vibey/tree/develop/plugins/wireless-technologies-and-rf-engineering) | 0.1.0 | wireless | 6 | Why wireless is hard, propagation & the link budget, modulation & multiple access, antenna gain, pattern & matching, spectrum & duty-cycle limits, Wi-Fi generations, channel planning & roaming, Bluetooth profiles, BLE GATT, advertising & connection intervals, NFC & RFID, Thread, Zigbee & Matter, LoRa & LPWAN, LTE-M & NB-IoT, UWB ranging, choosing a radio, antenna integration & ground planes, regulatory & carrier certification, low-power duty-cycle arithmetic, provisioning & onboarding, RF debugging, wireless security, coexistence, positioning & sensing |
| [working-with-wood-and-metal](https://github.com/the-vibey-project/vibey/tree/develop/plugins/working-with-wood-and-metal) | 0.1.0 | crafts | 5 | Wood vs metal compared, shop safety, reading wood — grain, figure & moisture, stock preparation, layout & marking, hand tools, sharpening, machines, the table saw & kickback, joinery technique, glue-ups & clamping, wood finishing, shop alloys, speeds, feeds & workholding, marking out, cutting metal, drilling & tapping, lathe & mill work, welding processes, brazing & soldering, forming & forging, heat treatment, metal finishing, fasteners & fits, calipers & micrometers, dust & welding fume control |
| [writing-craft](https://github.com/the-vibey-project/vibey/tree/develop/plugins/writing-craft) | 0.2.0 | content | 6 | White papers, prose mechanics, technical prose, narrative, legal briefs, journal publishability criteria |

Browse every skill's full text under [`plugins/`](https://github.com/the-vibey-project/vibey/tree/develop/plugins).

## How it works

```text
.claude-plugin/marketplace.json
    Marketplace manifest, the entry point Claude Code reads
plugins/<plugin>/.claude-plugin/plugin.json
    Plugin manifest
plugins/<plugin>/README.md
    Plugin overview and skill list
plugins/<plugin>/skills/<skill>/SKILL.md
    One skill: YAML frontmatter (name, trigger) and the reference
src/vibey/{application,bootstrap,cli}/skills/
    The vibey-skills CLI and retrieval context engine
scripts/skills/
    Manifest validator, link checker and catalogue sync
```

The CLI can also index the skills, so an agent can retrieve the parts a task needs:

1. `vibey-skills index build` compiles every `SKILL.md` into a local search index.
2. `search` queries it.
3. `packet` assembles a budgeted context packet for an agent.
4. `evaluate` scores retrieval quality.

The [retrieval context engine](https://github.com/the-vibey-project/vibey/blob/develop/docs/skills/rag-context-engine.md) page explains each step.

## Docs & links

**This project**

- **[Documentation](https://github.com/the-vibey-project/vibey/blob/develop/docs/skills/index.md)**
- [Installation](https://github.com/the-vibey-project/vibey/blob/develop/docs/skills/installation.md)
- [Usage](https://github.com/the-vibey-project/vibey/blob/develop/docs/skills/usage.md)
- [Plugin sources](https://github.com/the-vibey-project/vibey/tree/develop/plugins). The skills reference is generated from them, one page per plugin
  and per skill.
- **[PyPI (`vibey-engine`)](https://pypi.org/project/vibey-engine/)**
- **[Releases](https://github.com/the-vibey-project/vibey/releases)**
- **[Issues](https://github.com/the-vibey-project/vibey/issues)**

**The repository**

- **[CONTRIBUTING.md](https://github.com/the-vibey-project/vibey/blob/develop/CONTRIBUTING.md)**
- **[SECURITY.md](https://github.com/the-vibey-project/vibey/blob/develop/SECURITY.md)**
- **[CODE_OF_CONDUCT.md](https://github.com/the-vibey-project/vibey/blob/develop/CODE_OF_CONDUCT.md)**
- **[CLAUDE.md](https://github.com/the-vibey-project/vibey/blob/develop/CLAUDE.md)** (repository conventions)

**Claude Code docs**

- [Plugins](https://code.claude.com/docs/en/plugins)
- [Plugin marketplaces](https://code.claude.com/docs/en/plugin-marketplaces)
- [Agent Skills](https://code.claude.com/docs/en/skills)

## Related projects

These belong to the same open-source family. The first three entries are MIT-licensed and ship
inside the one [`vibey-engine`](https://pypi.org/project/vibey-engine/) package (vibey ADR-0037).

- **[claudeloop](https://github.com/the-vibey-project/vibey/tree/develop/src/vibey/domain/claudeloop)** and
  **[codexloop](https://github.com/the-vibey-project/vibey/tree/develop/src/vibey/domain/codexloop)** run coding sessions on their own. They share one
  contract and drive different vendors.
- **[vibey](https://github.com/the-vibey-project/vibey)** is the six-phase queue conductor over the
  loop runners.
- **[vibey-bootstrap](https://github.com/the-vibey-project/vibey/tree/develop/src/vibey/infrastructure/bootstrap)** is the Azure Functions
  cross-cutting layer that the `vibey-bootstrap` plugin documents. It was formerly
  `azure-bootstrap`.
- **[clippy-pet](https://github.com/adammatthewsteinberger/clippy-pet)** is the fun one, in its own
  repository.

**Background reading**

- The [vibey research paper](https://the-vibey-project.github.io/vibey/main/paper/)
  ([PDF](https://the-vibey-project.github.io/vibey/main/paper.pdf)).
- The vibey book ([PDF](https://the-vibey-project.github.io/vibey/main/book.pdf),
  [EPUB](https://the-vibey-project.github.io/vibey/main/book.epub),
  [print HTML](https://the-vibey-project.github.io/vibey/main/book-print.html)).

## Contributing

Nearly every contribution is Markdown (skill content) or JSON (manifests). To add or change a
plugin:

1. Edit under `plugins/<name>/`.
2. Bump `version` in its `plugin.json`.
3. Mirror `version` / `description` / `category` into `plugins/.claude-plugin/marketplace.json`.
4. Render the root `.claude-plugin/marketplace.json` from it, from the repository root:

   ```bash
   uv run vibey-gh marketplace
   ```

5. Add or update its row in [the table above](#plugins). Keep one row per plugin, in alphabetical
   order.
6. Rewrite the counts from the tree:

   ```bash
   python3 scripts/skills/sync_catalogue_surfaces.py --write
   ```

7. Run the checks:

   ```bash
   python3 scripts/skills/sync_catalogue_surfaces.py --check
   python3 scripts/skills/validate_manifests.py
   uv run pytest tests/infrastructure/skills tests/application/skills --no-cov
   ```

`sync_catalogue_surfaces.py` keeps the plugin and skill counts true on the surfaces it lists, and
`--check` fails on any drift there. It leaves alone a line marked `counts:historical`.

This page is not one of those surfaces, so update its rows and counts by hand.
The test `tests/infrastructure/skills/test_catalogue_counts.py` fails the build on a stale row in
the table. It also fails on a stale count in the surfaces it reads.

Branch from `develop`; pull requests need green CI.
[CONTRIBUTING.md](https://github.com/the-vibey-project/vibey/blob/develop/CONTRIBUTING.md) has the full workflow.

## Releases

This marketplace has no release pipeline of its own, because it ships inside `vibey-engine`. The
fingerprint check, version derivation, merge train and promotion are the repository's.
[`vibey-gh`](https://github.com/the-vibey-project/vibey/blob/develop/docs/gh/README.md) runs them (vibey ADR-0021, ADR-0037).

## License & attribution

[MIT](https://github.com/the-vibey-project/vibey/blob/develop/LICENSE) © 2026 The Vizius Group and Adam Matthew Steinberger.
Contributions are accepted under the same license.

vibey-skills was originally developed as `TheViziusGroup/vibe-engineering-skills` by Adam
Matthew Steinberger while at The Vizius Group. It is republished here with the permission of
The Vizius Group. [NOTICE.md](https://github.com/the-vibey-project/vibey/blob/develop/docs/skills/notice.md) has the full notice.

## Where next

- [Usage docs](https://github.com/the-vibey-project/vibey/blob/develop/docs/skills/usage.md):
  every option of `vibey-skills install` and `marketplace`.
- [The retrieval context engine](https://github.com/the-vibey-project/vibey/blob/develop/docs/skills/rag-context-engine.md):
  how `index`, `search`, `packet` and `evaluate` work.
- [ADR-0103](https://github.com/the-vibey-project/vibey/blob/develop/docs/architecture/decisions/0103-the-loop-capability-bundle.md):
  how vibey's loops are given plugins from this marketplace.

## Say it in one line

vibey-skills is a catalogue of source-cited skills you can add to Claude Code with one
marketplace command, or copy into any agent with `vibey-skills install`.

---

Built by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com) · [more open source](https://vibewithadam.matthewsteinberger.com/open-source)

Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
