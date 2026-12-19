---
description: The ready-built files attached to every vibey release, for each krypton app and platform, how to check a download, what is signed, and how to install each.
---

# Download a krypton app and check it

> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** Every vibey release on
> [GitHub Releases](https://github.com/the-vibey-project/vibey/releases) attaches a ready-built
> file for the VS Code extension and the Python distributions plus `SHA256SUMS` and a
> build-provenance attestation. Find your file in [the table](#what-each-release-carries),
> download it, check it with one command, then install it. A few minutes, plus the download.
> vibey itself installs with the one command on [Install](install.md).

This page is for anyone choosing which file to download. The install steps are on
[Install](install.md). Windows is not a supported platform,
so nothing here is built for it.

## The lesson

Daniel had two files in his Downloads folder with nearly the same name and was not sure which
one he had clicked.

**Daniel:** Professor, the release page has a file called `SHA256SUMS`, and the download page
talks about attestations and signatures. Are those three names for one thing?

**Professor Feynman:** Three different things. Think of a parcel. The checksum is a list, sent
separately, of exactly what should be in the box. You unpack and compare. If one item differs,
you know the parcel was damaged or swapped on the way.

**Daniel:** And the attestation?

**Professor Feynman:** That is the delivery note from the factory, stamped by the carrier: this
box was packed by this machine, from this order, on this day. It tells you where the file came
from. GitHub stamps it, so you can check it with GitHub's own tool.

**Daniel:** Then a signature is the same as the delivery note?

**Professor Feynman:** No, and that is the gap worth closing. A signature is the maker's own
seal, which your computer itself checks before it opens the box: Apple's for a Mac app, Google's
or a store's for a phone app. An attestation says where a file came from; it does not make your
Mac trust it. That is why the macOS app, which carries only an ad-hoc seal today, still needs you
to say "open anyway" once.

**Daniel:** So the checksum says the file is unchanged, the attestation says which build made
it, and the signature is what my computer checks before it runs it.

**Professor Feynman:** Exactly. And the table on this page says, for every file, which seal it
has, so nothing is promised that is not there. The picture stops in one place: a parcel's list
travels in a separate envelope, and `SHA256SUMS` sits on the same release page, so it proves the
download is intact, not that the page itself is honest. The attestation covers that.

## Do it

1. **Find your file** in [the table below](#what-each-release-carries). `<version>` is that
   app's own version (0.4.0 at the time of writing).

2. **Download it and `SHA256SUMS`** from the same release on
   [GitHub Releases](https://github.com/the-vibey-project/vibey/releases), into one folder.

3. **Check it.** In that folder:

   ```bash
   shasum -a 256 --check --ignore-missing SHA256SUMS   # macOS
   sha256sum --check --ignore-missing SHA256SUMS       # Linux
   ```

   You should see your file's name followed by `OK`. Anything else means the file is damaged or
   not the release's: download it again.

4. **Optionally, check where it came from**, with the GitHub CLI:

   ```bash
   gh attestation verify krypton-desktop-<version>-linux-x86_64.flatpak --repo the-vibey-project/vibey
   ```

   You should see that the attestation verified against the `the-vibey-project/vibey` repository.

5. **Install it** with the steps on [Install](install.md),
   or the one-line install in the table's last column.

## Daniel's teach-back

**Daniel:** Each release carries one file per app and platform, plus `SHA256SUMS`. I check my
download against `SHA256SUMS` and look for `OK`. If I want to know which build made it, I verify
its attestation with `gh attestation verify`. And the Signing column tells me whether my computer
will trust the file by itself, or whether I have to confirm it once, as with the Mac app.

**Professor Feynman:** Right. One more: the iOS file is in the table but cannot be installed by
opening it, and the web bundle cannot reach a hub today. The notes under the table say why.

## The details

Every vibey release on GitHub carries ready-built files for each user interface, on each
platform the project supports. They are attached to the release's page under
[Releases](https://github.com/the-vibey-project/vibey/releases), beside the source archives.
Each file is built from the released commit by
[`release-binaries.yml`](https://github.com/the-vibey-project/vibey/blob/develop/.github/workflows/release-binaries.yml)
after the release has been published to PyPI.

The Python files here (the `vibey-engine` wheel and source distribution) are
the same bytes PyPI serves, attached so that one release page has everything. The usual way to
install vibey is the one command on [Install](install.md), which installs from PyPI.

A release carries thirteen files and `SHA256SUMS`: four Linux builds of the desktop client and
its macOS `.dmg`, the web bundle, the Android and iOS packages, the VS Code extension, and the
wheel and source distribution of each of the two Python packages. The iOS package is built only
while its credential is set, so without it there are twelve. `vibey-v0.4.0`, the latest release,
carries all thirteen. The version numbers were reset to 0.x in November 2026 (#1898); under the
retired 3.x numbering, 3.3.0 was the first release to attach any files (eleven), and 3.4.0 added
the macOS and iOS builds. The table below is the declaration, and it is generated, so it is the
one to trust if this paragraph ever disagrees with it.

## What each release carries

<!-- BEGIN GENERATED release:downloads — regenerated by scripts/release_binaries.py -->
*Generated from [`scripts/release_binaries.toml`](https://github.com/the-vibey-project/vibey/blob/develop/scripts/release_binaries.toml) by `scripts/release_binaries.py render`; do not edit inside these markers. `<version>` is each interface's own version.*

| Interface | Platform | Architecture | File | Signing |
|---|---|---|---|---|
| krypton for VS Code | VS Code 1.90 or newer, on Linux and macOS | any | `krypton-vscode-<version>.vsix` | Unsigned |
| vibey CLI and TUI | Linux and macOS, any architecture (Python 3.12+) | any | `vibey_engine-<version>-py3-none-any.whl`<br>`vibey_engine-<version>.tar.gz` | The bytes PyPI serves, SHA-256 checked against PyPI |

Every file is listed in `SHA256SUMS` beside it, with its SHA-256, and carries a GitHub build-provenance attestation.

### Installing each

- **krypton for VS Code, VS Code 1.90 or newer, on Linux and macOS**: The same `vsce package` CI builds and smoke-tests in a real VS Code. `code --install-extension krypton-vscode-<version>.vsix`
- **vibey CLI and TUI, Linux and macOS, any architecture (Python 3.12+)**: The wheel and sdist PyPI serves, fetched and checked against PyPI's own SHA-256 digests. `vibey` and its TUI, every engine and every tool are in this one wheel (ADR-0037). `uv tool install ./vibey_engine-<version>-py3-none-any.whl`
<!-- END GENERATED release:downloads -->

### The nightly

Every night something the interfaces ship from has changed on `develop` (anything under
`clients/`, `packages/vibey-core/` or the root npm manifests), the same builders run on the
integration branch and publish the files above to one rolling prerelease,
[`krypton-nightly`](https://github.com/the-vibey-project/vibey/releases/tag/krypton-nightly).
Its tag moves to the commit it was built from. It is a prerelease and never the latest release,
it reaches no store, PyPI or Open VSX, and it carries the same `SHA256SUMS` and
build-provenance attestation as a versioned release, so it is checked the same way, and each
file is signed exactly as a release's is, by whichever credentials the repository holds. A
target that needs a credential the repository lacks is left out of the nightly without opening
a tracking issue; the versioned release keeps that issue. A night when nothing changed builds
nothing. To build one now, run **Release binaries** from the Actions tab on `develop` with
*nightly* ticked
([ADR-0084](../architecture/decisions/0084-krypton-nightly.md)).

### An attestation is not a signature

An attestation records which workflow run, from which commit, produced the file. It shows where
a file came from; it is not a code signature, and it does not make your operating system trust
the file. The Signing column says which files are signed and with what.

### Where the list comes from

The table above is generated from
[`scripts/release_binaries.toml`](https://github.com/the-vibey-project/vibey/blob/develop/scripts/release_binaries.toml).
That file declares each target as one of three kinds:

- **built** on every release;
- **built only while a credential is set**: a release made without it builds nothing for
  that target, says so, and keeps one tracking issue open;
- **not supported**, with the reason.

The release workflow builds from the same file. `python scripts/release_binaries.py check`
fails when the workflow, this page and the file disagree
(`tests/meta/test_release_binaries.py` runs it in CI).

## When it goes wrong

| What you see | What it means | What to do |
|---|---|---|
| `shasum` or `sha256sum` prints `FAILED` for your file | The download is damaged, incomplete, or not the release's file. | Delete it and download it again from the release page. |
| `SHA256SUMS: No such file or directory` | `SHA256SUMS` is not in the folder you ran the command in. | Download `SHA256SUMS` from the same release into the same folder. |
| `no file was verified`, or nothing at all about your file | Your file's name differs from the release's (a browser may add ` (1)`), so the list does not name it. | Rename it to the exact name in the release, or download it again into an empty folder. |
| A file for your platform is missing from a release | It needs a credential the repository did not hold, or the platform is not supported. | See the two lists under the table; the nightly may carry it. |

## Where next

- [Install](install.md): the one command for vibey itself, and every app's install steps.
- [Let another LLM drive vibey](drive-from-an-llm.md): use Claude Code or another chat tool
  instead of an app.
- [VS Code extension](vscode-extension.md): what the editor extension does once installed.

## Say it in one line

Each vibey release attaches a file per krypton app plus SHA256SUMS; check your download for OK,
and the Signing column tells you what your computer will trust by itself.
