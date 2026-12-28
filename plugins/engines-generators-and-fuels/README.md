# Engines, Generators, and Fuel Sources

Helps you choose, build or repair a specific engine or generator, and pick its fuel. It covers the physics that limits them all, the cycles that chase that limit, and what you would actually build.

**Use it when** the question is which cycle, which fuel, what efficiency to expect, what to build and what will hurt you. It is a reference to look things up in. It does not teach the subject from the start.

```text
/plugin install engines-generators-and-fuels@vibey
```

## Before you rely on it

This pack describes machines that kill people.

- Boiler explosions were the leading industrial killer of the 19th century.
- Every engine produces carbon monoxide, which is colourless and odourless.
- Generator output is mains voltage.
- Steam at 10 bar is invisible at the leak point and causes instantaneous third-degree burns.

**Never cap or bypass a safety valve. Never run an engine indoors. Never backfeed a generator through a wall outlet.**

§21, in `engines-safety-and-reference`, carries the full set of warnings and prevention rules. The build sections repeat the ones that bear on them.

None of this is a substitute for a boiler designed to code, a certified relief valve, a qualified inspection, or an electrician.

## The one idea behind it

> Every improvement to every engine cycle is the same idea in different clothes: move heat addition
> to a **higher** average temperature, or heat rejection to a **lower** one. Superheating, reheating,
> regeneration, intercooling, combined cycles, higher compression ratios — all of them serve that one
> goal. There is no other lever.

This is the Carnot ceiling, `η = 1 − T_C/T_H`, restated as engineering practice. The ceiling is the best efficiency any heat engine can reach between two temperatures.

So the limit on engine efficiency is usually a **materials** problem, not a thermodynamics one. The task is finding metals that survive a higher T_H, the hot-side temperature.

## Skills

The reference is split into 7 skills, so a task loads only the part it needs.

- **engines-thermodynamics-and-the-carnot-ceiling** (§1–§3): the four laws, the steady-flow energy equation and why enthalpy exists, entropy as unavailable energy, the Carnot ceiling, and how working fluids change phase.
- **engines-rankine-steam-engines-and-turbines** (§4–§6):
  - The Rankine (steam) cycle and its five improvements.
  - Reciprocating engines (cut-off, compounding, uniflow) and turbines (impulse versus reaction, Euler, specific speed).
  - Practical builds from model size to 10 kW.
- **engines-otto-diesel-brayton-stirling-and-combined-cycles** (§7–§11): Otto and knock, Diesel and its exhaust aftertreatment, Brayton and the back-work ratio, Stirling, and the combined cycle.
- **engines-generators-and-house-power** (§12–§14): from Faraday to back-EMF, the four generator types, AC versus DC, and sizing, building and switching a house power system.
- **engines-fuels-and-combustion** (§15–§17): every fuel with its energy density and matching engine, sources that don't burn anything, higher and lower heating values (HHV and LHV), and combustion chemistry.
- **engines-rebuilding-engines-materials-and-tolerances** (§18–§20): engine anatomy, the five-step rebuild, engine computer (ECU) fuel trims, forced induction, materials, manufacturing processes and tolerance thinking.
- **engines-safety-and-reference** (§21–§23): the six things that kill, the glossary, and the books that actually teach this.

## How to read it

- **Section numbers are shared across the set.** `§N → skill` means section N, in that skill.
- **The physics does not expire.** The laws, cycles and equations here are durable.
- **Efficiency figures drift.** Figures for current plant and practice are marked where they appear.

## Related plugins

These plugins treat neighbouring ground as whole disciplines. This pack goes engine by engine.

- `thermodynamics-fluid-mechanics`: the academic treatment of cycles, heat transfer and flow.
- `power-engineering`: the grid side, with generation at scale, protection, SCADA and markets.
- `electrical-engineering` and `electromagnetism-and-electricity`: the machine and field theory under §12.
- `manufacturing-mechanical-engineering-for-software-devs`: process families and design for manufacture under §20.
- `automotive-software`: the electronic and network side of the vehicle, where §19 stops.
