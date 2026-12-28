<!-- Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)). -->
# The design system

> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** To change how a vibey surface looks or sounds, edit a token in
> `design/tokens/` and run `python3 scripts/design/generate.py`. The docs sites and the paper
> read the files it generates.

Every colour, face, size, space, radius, shadow, curve and sound cue on a vibey surface comes
from one place: `design/tokens/`. When each surface keeps its own colours, the copies drift apart.

The docs sites, the paper and the surfaces that remain read generated forms of those tokens. They
add no colour of their own. The decision is
[ADR-0066](../architecture/decisions/0066-one-design-system-for-every-surface.md).

This page is for anyone changing how a surface looks or sounds. The [steps](#changing-anything)
are at the end.

## Two names, one atom

- **vibey** is the project, the engine and its documentation. Its wordmark is `vibey` in a
  monoline stroke, with the atom as the dot on the i.
- **krypton** was the name of the retired apps and UIs: the desktop app, the mobile and web
  app, and the editor (ADR-0108). Its wordmark is `krypton`, with the atom inside the o. The app
  icons are krypton's too. All of these stay in the design system as identity assets.

## The tokens

A token is one named design value. The files use the DTCG format (the Design Tokens Community
Group specification 2025.10), in which each token has a `$value` and a `$type`. A value written
`{color.violet.425}` refers to another token.

| File | What it holds |
|---|---|
| `color.primitive.tokens.json` | Tier 1: the palette |
| `color.dark.tokens.json`, `color.light.tokens.json` | Tier 2: roles, with the same names in both themes |
| `color.print.tokens.json` | The paper's 17 TikZ colours, `vibeyink` to `vibeymist`, unchanged |
| `type.tokens.json` | Font families, weights, sizes, line heights and the named text styles |
| `space.tokens.json` | Spacing on a 4 px grid, corner radii, border widths |
| `elevation.tokens.json` | Shadows, 0 to 4 |
| `motion.tokens.json` | Durations, easings, transitions and their reduced-motion twins ([Motion](motion.md)) |
| `sound.tokens.json` | Sound events and their length budgets |

The palette's hues are night, slate, violet, blue, cyan, teal, mint, green, gold, orange, red and
magenta. The audio files for the sound events will go in `design/sounds/`, which does not exist
yet.

### Roles: what a component may use

A role names what a colour is for, such as `text.primary`. **Components use tier-2 roles only**,
never a primitive and never a raw hex. The roles are:

- **Surfaces:** `bg.canvas`, `bg.surface`, `bg.raised`, `bg.overlay`, `bg.code`.
- **Borders and focus:** `border.subtle`, `border.strong`, `focus.ring`.
- **Text:** `text.primary`, `text.secondary`, `text.tertiary`, `text.link`, `text.link-hover`,
  `text.on-accent`.
- **Accent:** `accent.default`, `accent.hover`, `accent.subtle`.
- **Status:** `status.success`, `status.warning`, `status.danger`, `status.info` and
  `status.ultra`. ULTRA is magenta, distinct from every other status.
- **Lanes and jobs:** `state.queued`, `state.running`, `state.awaiting-human`, `state.parked`,
  `state.succeeded`, `state.failed`, `state.cancelled`, `state.ultra`.
- **Charts:** `lane.1` to `lane.8`.
- **Code and decoration:** `syntax.*` for code, and `effect.*` for glass, glow and grid
  washes. Effects are decoration only, never text.

## Contrast is declared, and proven

`design/contrast.json` lists every foreground/background pair a surface may draw. Each pair must
meet a WCAG 2.2 minimum: 4.5:1 for text, 3:1 for controls and chart marks.

All 182 pairs, counted across both themes, pass. To see each ratio:

```bash
python3 scripts/design/generate.py --contrast
```

Code blocks on the docs site stay dark in both themes, by design.

## Three theme modes

Every GUI the project ships offers **Light**, **Dark** and **System**. System is the default: it
follows the operating system and switches live. A reader's choice persists per device.

The docs site has a three-way switch in its navigation bar. Its CSS follows
`prefers-color-scheme` by default, and `data-theme="light"` or `"dark"` on the root element
overrides that.

## Type

- **Screens:** Inter.
- **Code and lanes:** JetBrains Mono, falling back to the platform monospace.
- **Print:** TeX Gyre Termes, Heros and Cursor.

The named styles are display, headline, title, subtitle, body, label, caption, overline and code.

## The mark: a krypton atom

The mark is krypton's most abundant isotope, Kr-84, with nothing else beside it:

- a nucleus of **36 protons and 48 neutrons**, packed as small lit spheres in two token
  colours, with the protons spread evenly among the neutrons;
- **four concentric shells** carrying the Bohr counts **2, 8, 18 and 8** electrons, each
  electron smaller than a nucleon;
- shell radii that grow as n² (1 : 4 : 9 : 16), **relaxed** so that the 84-nucleon cluster
  fits inside the first shell;
- each shell's electrons turned so the whole is balanced.

Where the mark is animated (web, apps, the splash screen), the shells turn gently at different
speeds, the outer ones slower. Under reduced motion, every electron rests where the static mark
draws it.

### Levels of detail

**A hundred and twenty particles cannot be drawn at 16 px,** so the mark has four levels of
detail. As it shrinks, the shells move toward even spacing.

| Level | Used at | Nucleus | Shells and electrons |
|---|---|---|---|
| full | 128 px and up | all 84 nucleons | four shells, 2/8/18/8 |
| medium | 48 to 64 px | a dozen nucleons | four shells, 2/4/6/4 |
| small | 22 to 32 px | a blob with five nucleons | four shells, one or two electrons each |
| tiny | 16 px | a blob with three nucleons | **two** shells |

The small level is also the dot on the i and the o of krypton. The tiny level drops to two shells
because four circles a pixel apart alias into a moiré.

## Generated outputs

One command writes the text outputs and the SVG masters. The stylesheets and the paper's palettes
carry a "generated, do not edit" header. The SVGs have no header, but the same rule holds.

```bash
python3 scripts/design/generate.py
```

To write every PNG as well, which takes about a minute:

```bash
python3 scripts/design/generate.py --rasters
```

**Web and documentation**

- `design/dist/css/tokens.css` is for any web surface: custom properties and the three theme
  modes.
- `docs/stylesheets/vibey.css`, and every docs site's copy, comes from `design/web/vibey.css`. The
  targets are listed in `design/design.json`.

**The research paper**

- `design/dist/tex/vibey-colours.tex`
- `src/vibey/infrastructure/gh/models/paper_palette.py`

**Identity**

- `design/identity/*.svg` holds the mark, the atom, both wordmarks and the lockups, in dark and
  light, with animated versions. It also holds the app-icon tiers, the Android adaptive layers and
  the social image.
- `design/dist/icons/` holds PNGs for the web: favicons, the apple-touch and PWA icons, and a
  1200×630 social preview. The hicolor, macOS, iOS and Android app icons went with the retired
  apps (ADR-0108).

The PNGs are drawn by a signed-distance renderer written in the standard library. It needs no
imaging dependency, and its output is the same to the byte on every machine.

### The docs script has its own generator

`docs/javascripts/channel.js`, and every docs site's copy, is compiled from `design/web/channel.ts`
by `scripts/typescript_artifacts.py` (sub-doctrine 9.f). Its targets are listed in
`scripts/typescript_artifacts.toml`.

## Changing anything

1. Edit a token, or `design/web/*` for the docs stylesheet and script.
2. Run the generator, adding `--rasters` if the identity changed. For the docs script, run
   `python3 scripts/typescript_artifacts.py` instead.
3. Commit the outputs with the change.

`tests/meta/test_design_tokens_generated.py` fails if any output differs from what the tokens
generate. It also runs the contrast audit.

A Figma mirror of the tokens is linked from the ADR. The JSON stays the source of truth.
