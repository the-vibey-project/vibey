# Biblical Languages, Translation, Textual Criticism, Archaeology and History

Follows the Bible from the first manuscripts to the copy on your shelf. It covers the languages, how translators work, how scholars decide which words are original, and how archaeology and history test the text.

**Use it when** you have a question about the biblical text, its translation or its historical setting. It also shows where, in the source's words, textual criticism, archaeology and history all fail together when discipline slips.

```text
/plugin install biblical-languages-texts-archaeology-and-history@vibey
```

## Before you rely on it

**Claim markers come from the source.** The pack keeps each marker exactly where the source put it. Claims the source leaves unmarked are unmarked here too.

- **\[settled\]**: broad consensus across confessional and secular scholarship.
- **\[majority\]**: the mainstream position, with a live minority dissent worth knowing.
- **\[contested\]**: genuinely disputed among competent specialists.
- **\[as of 2026\]**: a status fact likely to change.

**Contested questions stay contested.** The pack does not resolve them. They include the Hebrew verbal system, linguistic dating, verbal aspect and the details of the CBGM (a computer-assisted method in textual criticism). They also include the Iron Age chronology, Khirbet Qeiyafa, the Quirinius census, the criteria of authenticity, and the resurrection claim at the boundary of historical method.

**Dated facts are dated.** The source's author checked them against live sources on September 30, 2026. They have **not** been re-checked for this pack. They include:

- edition status: BHQ fascicles, the Göttingen Septuagint, NA29, and the ECM target of 2030;
- translation statistics, and the ESV and Catholic American Bible updates;
- AI drafting in field translation, and the 2026 archaeological finds.

§38 in `bible-reference` lists what remains open.

**Scope.** This is a survey of the disciplines and their ethics, as the source reports the state of each field. It reports positions across confessional and secular scholarship. Where it says what historians broadly agree on (§27.5), it also says why the list is short. It says, too, where agreement on facts does not settle conclusions.

## Why it is one reference

> This is built as one connected system, not nine separate essays, because that is how the
> disciplines actually work. A translator cannot choose a word until a textual critic has decided
> which words are there; a textual critic weighs manuscripts that archaeologists dug up and
> palaeographers dated; historians use all of it and then argue about what it means.

## Skills

The reference is split into 9 skills, so a task loads only the part it needs.

- **bible-hebrew-aramaic-and-greek** (Part I note, §1–§2): the original languages.
  - Hebrew and Aramaic: the three layers of a printed Hebrew Bible and the Masorah, the great codices, the linguistic-dating fight and grammar essentials. Also the unsolved verbal system, Biblical Aramaic, the Hebrew toolkit and the hard words.
  - Greek: Koine and the papyri, Semitisms, and the verbal-aspect and deponency debates. Also the Septuagint: legend, reality, Vorlage, recensions and editions.
- **bible-latin-german-and-english** (§3–§5): the translation languages.
  - Latin: the Vetus Latina, Jerome and the composite Vulgate, its later history, Christian Latin, renderings that changed Western history, and Catholic translation policy.
  - German: from Gothic to Luther to the Lutherbibel 2017 and the modern German landscape.
  - English: Old English, Wycliffe, Tyndale, Geneva, how the KJV was actually made, and the modern translations and their spectrum.
- **bible-how-translation-is-done** (Part II intro, §6–§7): the process of translating.
  - Committees: governance and the translation-philosophy document, base texts, drafting, review, votes, the hardest problems, and translation theory in one table.
  - Minority-language field work in 2026: the scale, who translates, the eight stages, the software stack and AI drafting.
- **bible-textual-criticism** (§8–§13): how the wording is established.
  - Method: the basic problem, how copying errors happen, and external and internal evidence.
  - New Testament: the story from Erasmus to NA29 and the ECM, how many manuscripts, key witnesses, text-types, the CBGM and the initial text. Also how much is uncertain, the famous variants and positions in the field.
  - Also the Hebrew Bible's plural text and its three editorial philosophies, digital tools and new science.
- **bible-archaeology** (§14–§22): what archaeology is and is not, the history of biblical archaeology, and the fieldwork cycle. Also stratigraphy, dating, the science toolbox, epigraphy, the big debates, the 2026 snapshot, and reading archaeology headlines.
- **bible-history-and-historical-method** (§23–§28): the discipline of history.
  - Method: what history is, how the field developed, the historian's steps, ancient-history problems and the historical-critical toolkit.
  - Jesus: the Synoptic Problem, the quests for the historical Jesus, the criteria of authenticity and their critique.
  - Consensus: what historians broadly agree on, and how consensus forms.
- **bible-forgeries-looting-and-provenance** (Part VI intro, §29–§31): why provenance (an object's ownership history) matters, the case files every student should know, and archaeology and politics in the Holy Land.
- **bible-three-verses-through-the-pipeline** (Part VII intro, §32–§34): Isaiah 7:14, Deuteronomy 32:8 and Luke 2:1–2, each walked through every discipline with its lesson.
- **bible-reference** (front matter, §35–§38, sources): how to use the reference, including the confidence markers and the map. Also learning paths, free and digital tools, the glossary, what is open as of 2026, sources and method.

## How to read it

- **Section numbers are the source's own**, shared by all 9 skills.
- **Pointers name the skill.** A reference written as `§N → skill` points into that sibling skill.

## Where the text comes from

### How the source maps to the skills

The split follows the source's own eight parts, with one exception. Part I is divided at its natural seam:

- the original languages: Hebrew and Aramaic (§1) and Greek (§2);
- the translation languages (§3–§5).

So every numbered section, §1–§38, lands in exactly one skill. The unnumbered material lands like this:

| Source material | Lands in |
|---|---|
| Title and compiled-on note | `bible-reference` (*About the source*) |
| *How to use this document*: marker table and map | `bible-reference` |
| Part I's note on the phrase "biblical X" | `bible-hebrew-aramaic-and-greek` |
| Part II's two-worlds introduction | `bible-how-translation-is-done` |
| Part VI's introduction | `bible-forgeries-looting-and-provenance` |
| Part VII's introduction | `bible-three-verses-through-the-pipeline` |
| *Sources consulted*, packs-consulted line, method note | `bible-reference` |

### What the pack changed

The source's text is carried word for word, and nothing in it was summarised. These things changed:

- **Headings.** Section headings are written `§N Title` (the source writes `N. Title`) so pointers can name them.
- **Part headings.** The source's `PART` lines are carried in each skill's banner, re-cased from capitals. They remain headings only for Parts with their own introductory text (I, II, VI and VII).
- **Sources heading.** "SOURCES CONSULTED" became *Sources consulted*.
- **Title note.** The title and compiled-on note are quoted under *About the source* in `bible-reference`.
- **Pointers.** A cross-part pointer such as "(Part III)" now also names its section and skill. §21's "(above)" pointed at §13, now in another skill, so that pointer replaced it.
- **One pack note**, in bold brackets and labelled as the pack's, sits at the Wycliffe figures (below).

The pack also adds some material around the source, all of it labelled or structural:

- the frontmatter description;
- the banner and marker legend at the top of each skill;
- a short **Pack orientation** paragraph;
- a closing **Where to go next (pack navigation, not source text)** list;
- the pointer table in `bible-reference`.

### One source figure that does not add up

§7.1 gives these Wycliffe New Zealand statistics:

- 805 languages with a full Bible;
- 1,842 with only a New Testament;
- 1,520 with only portions;
- "out of 7,393 known living languages — with 3,229 languages having no known Scripture."

The four figures sum to 7,396, not 7,393. 7,396 is the Wycliffe Global Alliance total quoted in the bullet above them. The source does not say which figure differs, and the pack does not guess. All are carried as printed, with a pack note beside them. The source's own caution applies: such counts are approximate.

## Related plugins

- `evangelism-apologetics-and-church-planting`: the source consulted its resurrection and Scripture skill, for the caution that transmission is not veracity.
- `engineering-process`: the source consulted its `research-methodology` skill for source evaluation and citation standards.

The first pack and this source describe two figures differently. Each is carried as its source gives it:

- That pack treats an "over 99%" wording-reconstruction figure as defensible as stated, and indefensible once stretched. This source (§11.6) calls popular "99% certainty" claims advocacy summaries, not measured statistics.
- That pack gives "over 5,800" Greek manuscripts. §11.2 here says rounded figures of that kind come from older counts or different counting rules.
