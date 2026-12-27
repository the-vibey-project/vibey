# Contributing

The full workflow lives in [CONTRIBUTING.md](https://github.com/the-vibey-project/vibey/blob/develop/CONTRIBUTING.md), and repository conventions in
[CLAUDE.md](https://github.com/the-vibey-project/vibey/blob/develop/CLAUDE.md).

## The short version

A plugin is a directory under `plugins/`:

```
plugins/<plugin-name>/
  .claude-plugin/plugin.json    name, version, description, author
  README.md                     overview + skill list
  skills/<skill-name>/SKILL.md  one skill per directory
```

After any change:

1. Bump `version` in that plugin's `.claude-plugin/plugin.json`.
2. Mirror `version`, `description`, and `category` into `.claude-plugin/marketplace.json`.
3. Run the validator and the catalogue sync from the repository root. Both are stdlib-only:

   ```bash
   python3 scripts/skills/validate_manifests.py
   python3 scripts/skills/sync_catalogue_surfaces.py --check
   ```

## What belongs here

Skills must be **generally useful and vendor-neutral where possible**. Do not contribute
material specific to one organisation's internal systems: no internal hostnames, service
names, project codenames, resource identifiers, or findings about a private deployment. If a
skill can only be followed by people inside one company, it belongs in that company's own
private marketplace instead.

Inside `docs/`, use relative links so the strict docs build can verify them.

## Building the docs

These pages are built with the rest of the repository's documentation. From the repository root:

```bash
properdocs build --strict
```
