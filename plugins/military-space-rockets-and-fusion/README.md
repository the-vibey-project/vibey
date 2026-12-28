# Military Science, Rockets, Space, Fusion, and Mars

Explains strategy, which has an opponent, and engineering, which has only physics. Together they cover getting hard things done off the surface of a planet, or deciding whether to.

**Use it when** you have a question on military strategy, rocketry, spaceflight, fusion energy or Mars, especially one that crosses them. It is a reference to look things up in. It does not teach the subject from the start.

```text
/plugin install military-space-rockets-and-fusion@vibey
```

## Before you rely on it

This is **strategic theory and engineering physics**, and it stays exactly there.

- Part I is strategic studies at war-college survey level. It covers Clausewitz, Schelling and Kahn, deterrence, escalation thresholds, alliance credibility, doctrine, procurement and the law of armed conflict.
- Part IV is fusion **energy**: the Lawson criterion, D-T cross sections, confinement schemes, and why a demonstrated gain is still not a power plant.

It carries **no weapon design, device physics, yield calculation, targeting, or construction or employment detail**, in any of its twelve skills. That includes examples and tables. The source document does not contain that material, and a skill that went further would be inventing it.

The **law of armed conflict is central, not an appendix**. It sits inside `endeavour-logistics-doctrine-modern-conflict-and-the-law`, so loading only that military skill still brings it. It covers:

- distinction;
- proportionality, stated correctly: expected incidental civilian harm weighed against concrete and direct military advantage, never a casualty comparison between sides;
- military necessity, humanity and command responsibility.

## The idea behind each half

The military half opens on the line that sets it apart from every other subject in this marketplace:

> Military science is **not a science in the physics sense**. The object of study is a reactive,
> adapting adversary, which means no principle holds unconditionally and every advantage is
> temporary. Engineering has constraints; war has an opponent trying to invalidate your
> assumptions.

The engineering half is the mirror image, so it can be quantitative all the way down. **Three facts generate everything in rocket engineering:**

1. Momentum conservation with changing mass gives a logarithm. That is why rockets are 90% propellant and why staging exists.
2. A converging-diverging nozzle's performance splits cleanly into c* times C_F. So the combustion chamber and the nozzle can be measured and tuned separately.
3. Orbits are energy states, not altitudes. So the vis-viva equation settles most of mission design from two numbers.

## Skills

The reference is split into 12 skills, so a task loads only the part it needs.

All 12 names start with `endeavour-`. No single subject word covers these topics, and `mil-`, `rocket-`, `space-` and `nuclear-` are each taken by another pack here. Read it as the name of the whole undertaking. These are the names to look for when skills are installed flat.

### Strategy

- **endeavour-military-theory-levels-of-war-and-deterrence** (§1–§3):
  - Theory: Clausewitz, Sun Tzu and other traditions, Mahan against Corbett, and the bombing surveys.
  - The three levels of war, and why tactical success does not add up to more.
  - Deterrence by punishment and by denial, the measurement problem, nuclear survivability and the triad, escalation thresholds, alliances and grand strategy.
- **endeavour-logistics-doctrine-modern-conflict-and-the-law** (§4–§6):
  - Forces: structure and the readiness, modernization and size trilemma, logistics and the industrial base, doctrine and its rigidity paradox, intelligence and procurement.
  - Modern conflict: unmanned systems, cyber, space, information operations, irregular warfare and total defence.
  - The law of armed conflict in full.

### Rockets and spacecraft

- **endeavour-rocket-equation-nozzles-engines-and-propellants** (§7–§10): Tsiolkovsky's equation, staging and thrust, nozzle thermodynamics, flow separation, combustion chamber sizing (L\*) and injectors, turbomachinery, engine cycles, cooling and the Bartz correlation, and propellants.
- **endeavour-orbits-ascent-structures-and-reentry** (§11–§16): vis-viva and manoeuvres, J₂, sun-synchronous and Molniya orbits, and the ascent Δv budget with max-Q. Then buckling, balloon tanks, POGO, slosh and powered-descent guidance. Also Sutton-Graves heating, the entry corridor, and recurring failure physics.
- **endeavour-mission-architecture-and-spacecraft-subsystems** (§17–§22):
  - Design: the design cascade, the architecture trade, margins, redundancy and the named failures.
  - Subsystems: power, thermal, communications, navigation, attitude control, in-space propulsion, and entry, descent and landing (EDL).
  - Crew: radiation, bone loss, the SANS vision syndrome, life support (ECLSS) closure and MOXIE.
- **endeavour-satellites-flight-software-and-instruments** (§26–§28): orbit regimes and what constrains each, flight software, fault handling (FDIR) and safe mode, CCSDS command and telemetry, updates in flight, instruments, and COSPAR planetary protection categories.

### Fusion

- **endeavour-fusion-physics-confinement-and-engineering** (§23–§25): the binding energy curve, the Coulomb barrier, candidate reactions and the Lawson criterion. Then tokamaks, stellarators, direct and indirect drive. Also tritium breeding, 14 MeV neutron damage, divertor load, high-temperature superconducting (HTS) magnets, and the Q-definition trap.

### Mars

- **endeavour-the-martian-environment-and-in-situ-resources** (§29–§30): Mars as engineering numbers, and the water, CO₂ and regolith you can turn into propellant, air and structure.
- **endeavour-mars-mission-design-and-settlement** (§31–§32): launch windows and transfer, landing on Mars, relay communications, surface power, habitats, rovers, settlement life support, food as the largest open loop, and psychology.
- **endeavour-terraforming-warming-and-the-magnetic-field-problem** (§33–§35): what terraforming means, three habitability thresholds, the mass problem, five gas sources, warming strategies with both timescales, and the unsolved magnetic field problem.
- **endeavour-ecopoiesis-oxygen-timelines-and-ethics** (§36–§38): ecopoiesis (seeding a first ecosystem) and extremophiles, the oxygen problem, the missing nitrogen cycle, a four-phase timeline and paraterraforming. Then the ethics of deliberate contamination, the governance vacuum, and Venus.

### Lookup

- **endeavour-reference** (§39–§40): a 31-entry glossary across all six parts, each term pointing to its section, and the further-reading list in the source's own six groups.

## How to read it

- **Section numbers are shared across the set.** `§N → skill` means section N, in that skill.
- **Oversold claims are marked.** The source marks them carefully, and every one of those passages is kept.

The most important ones:

- **Q_scientific is not Q_engineering.** NIF measures its reported gains against laser energy delivered to the target, not the power the laser system draws from the wall. It stays a callout, because it is the most misread number in fusion.
- **Deterrence "working" for decades fits with having been repeatedly lucky.** You cannot observe deterrence succeeding. No attack is consistent with deterrence, and also with an adversary who never meant to attack.
- **The terraforming timeline keeps both columns.** The optimistic and conservative columns are the source's own. They are not a range to average, and they are never collapsed into one number.
- **The magnetic field and oxygen problems are unsolved**, and are presented that way. Needing 5×10¹⁶ kg of oxygen with essentially no reservoir is not an engineering margin.

## Related plugins

These plugins cover the ground as separate disciplines. This one treats it as one problem, from the political decision to the planet.

- `military-science-and-national-defence`: the strategy material as a six-skill survey, with more on civil-military relations and the intelligence cycle.
- `rocket-science` and `space-exploration`: propulsion and mission design, without the military or Mars-terraforming halves.
- `flight-software`: cFS, F Prime, MISRA and JPL standards, radiation effects and testing, in far more depth than §27 here.
- `aerospace-engineering`: the atmospheric side, with airfoils, drag, stability and control, air-breathing propulsion, aeroelasticity, flight test and certification.
- `nuclear-physics`: fission and fusion as physics, with cross sections, criticality, reactor types, fuel cycle and waste.
- `thermodynamics-fluid-mechanics`: the cycles, compressible flow and heat transfer under the nozzle, cooling and reentry sections.
- `newtonian-mechanics`: orbits, rotation and the inertia tensor from first principles.
- `engines-generators-and-fuels` and `power-engineering`: energy conversion on Earth and the grid, where fusion would have to land.
- `game-theory` and `political-science-human-systems-governance`: the theory behind deterrence, escalation and collective action.
