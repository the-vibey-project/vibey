---
description: How vibey's documentation is written. Bottom line first, plain technical explanation, commands that run as written, and nothing the code does not do.
---

# How we write vibey's documentation

> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** Every page answers "what is this and what do I do?" in its
> first screen, explains the idea in plain words, gives commands you can copy with the output
> you should see, and states nothing the code does not do. If a page and the code disagree,
> the page is wrong.

This page is the contract for anyone, person or model, who writes or edits a page here.

## The four promises

1. **Bottom line first.** A reader who stops after the first screen still leaves with the answer.
2. **Explained plainly.** Say what a thing does and why it matters, define a term the first time
   it appears, and use a concrete example where one helps. No characters, no scenes, no dialogue.
3. **Works when pasted.** Every command is complete, runs as written, and is followed by what
   you should see.
4. **True today.** Every fact comes from the code, the tests or a decision record. Describe what
   vibey does now. A plan or a goal is labelled as one, and lives in the roadmap, not in the
   product description.

## How vibey is described

vibey is **a free and open-source AI principal software engineer: a copilot for your Claude Code
or Codex session** that takes work from the first question to reviewed code, with engineering
discipline instead of AI slop. Lead with that and with what it does for the person at the
keyboard. Orchestration, queues and engines are how it works, so they come after.

- "Principal software engineer" describes the standard of work asked of it: questions before
  code, testable acceptance criteria, checks that are re-run, and a record of every decision.
  Show each of those. Do not ask the reader to take the label on trust.
- vibey works beside Claude Code and Codex and drives them. It does not replace them.
- Say which stage is on by default, which is opt-in, and which vibey does not do.

## The kinds of page

| Kind | Examples | BLUF | Notes |
|---|---|---|---|
| Front door | `README.md`, `docs/index.md` | Yes, with the install command and the connect steps | The two standard blocks below appear here in full |
| Guide | `docs/guides/*` | Yes | Task first; explanation where the reader needs it |
| Concept | `docs/plans/*`, case studies | Yes | A short plain-words introduction, then the precise text |
| Reference | `docs/reference/*`, package READMEs | Yes | Lookup first: tables, every flag, every default |
| Record | decision records, the canon, the changelog, the paper | No change | History and law are not rewritten for style |
| Agent file | `CLAUDE.md`, `AGENTS.md`, `GEMINI.md` | No | Facts only; generated sections stay generated |

## The shape of a page

In this order. Leave out a section only when it would be empty.

1. **Front matter** with a one-sentence `description:`. Quote it if it contains a colon.
2. **The title.** Say what the reader will be able to do.
3. **The BLUF block**, a `> [!IMPORTANT]` callout that opens `**Bottom Line Up Front (BLUF):**`.
   At most five lines: what this is, who it is for, the one thing to do, how long it takes,
   and what you will have afterwards.
4. **How it works**, when the reader needs it: a few short paragraphs, or a diagram.
5. **Do it.** Numbered steps. One action per step. Each command in its own fenced block with
   the language set, followed by "You should see:" and the real output.
6. **The details.** Tables, flags, defaults, limits, links to the decision record.
7. **When it goes wrong.** The message you see, what it means, the command that fixes it.
8. **Where next.** Two or three links, each saying why you would follow it.
9. **Say it in one line.** A single sentence under 240 characters that a reader could post to
   tell someone else what they learned. No hashtags, no hype.

## The bottom line, properly

- Lead with the answer, not the history.
- Name the command. If there is one command, show it.
- Give a number where you can: minutes, versions, counts.
- State a limit where the reader would hit it, as a fact: "Windows is not supported."

## Written to be read on a phone

People meet these pages in a feed, on a small screen, between other things.

- The first sentence is the hook. It states a real problem or a real result.
- Paragraphs are one to three sentences.
- One idea per paragraph, one action per step.
- Headings are things a person would search for.
- Tables for comparison, lists for steps, prose for reasons.
- A claim about what vibey can do links to what proves it: a test, a file, a decision record.

## Written for the person at the keyboard

- Show the shortest path to a first success, and say how long it takes.
- Commands are complete and safe to paste. No `<placeholders>` without saying what goes there.
- After a command, show what success looks like.
- Name the file a setting lives in and the exact key.
- Every error a reader is likely to meet has its message, its cause and its fix.
- Say which operating systems and versions a page was checked on.

## The two standard blocks

These two blocks are the same words wherever they appear. Copy them; do not rephrase them. If
the code changes, change them here first and then everywhere.

### Install vibey with one command

<!-- standard-block:install:start -->
> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** One command gets a new macOS or Linux machine ready for a first
> project, with a local model installed. Allow about 15 minutes, plus a model download of roughly
> 12 GB.
>
> ```bash
> curl -fsSL https://raw.githubusercontent.com/the-vibey-project/vibey/main/scripts/install.sh | sh -s -- --full
> ```
>
> - **Before:** install Claude Code and log in, because vibey builds with it by default. macOS also
>   needs Homebrew.
> - **During:** each step is named before it runs. Linux asks for your sudo password.
> - **After:** copy the `export` lines it prints into your shell profile (`~/.zshrc` or `~/.bashrc`).
>   On Linux other than Arch, setting up RabbitMQ is left to you.
<!-- standard-block:install:end -->

### Use vibey from your coding session

<!-- standard-block:llm-driver:start -->
> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** Four steps make vibey your copilot inside Claude Code. They take
> about 5 minutes once vibey is installed.
>
> 1. **Say where projects live.** Add these lines to your own `vibey.toml`, or create it:
>
>    ```toml
>    [hub]
>    projects_root = "~/vibey-projects"
>    ```
>
>    On macOS the file is `~/Library/Application Support/vibey/vibey.toml`. On Linux it is
>    `~/.config/vibey/vibey.toml`.
> 2. **Start the hub**, vibey's local service: `vibey hub start`. Use a new terminal, so it sees the
>    `export` lines from the install.
> 3. **Connect Claude Code** from the folder you will work in:
>    `vibey connect --client claude_code --yes`
> 4. **Ask.** Run `claude` in that folder, approve the `vibey` server, and type: *Use the vibey
>    tools: list my vibey projects and any open gates, then tell me what each one is waiting on.*
>    A gate is a question that waits for your answer.
<!-- standard-block:llm-driver:end -->

## Before you open the pull request

- Run the commands on the page.
- `uv run pytest tests/meta -q -o addopts="" -p no:cacheprovider` passes.
- `uv run vibey-gh corpus-index --check` passes.
- The page is in `properdocs.yml` if it is new.
- A change to a skill or a procedure is made in the Claude, Cursor, Codex and Antigravity trees
  in the same pull request.

## Say it in one line

vibey's docs put the answer first, explain it plainly, and never say more than the code does.
