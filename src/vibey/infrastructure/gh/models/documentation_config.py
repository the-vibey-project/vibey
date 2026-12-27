# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig


@dataclass(frozen=True)
class DocumentationConfig:
    enabled: bool = True
    ai_maintenance: bool = True
    model: str = "claude-sonnet-5"
    required_files: tuple[str, ...] = InfrastructureGhConfig.DEFAULT_DOCUMENTATION_FILES
    # The living roadmap (doctrine, vibey-gh#211): every project keeps an active roadmap
    # until its goal is reached AND its humans declare it done. The contract accepts
    # either docs/roadmap.md or ROADMAP.md. Opting out here silences only the
    # deterministic check — the exact-head review still judges roadmap liveness.
    require_roadmap: bool = True
    production_label: str = "Production"
    preview_label: str = "Preview"
    production_indexing: bool = True
    preview_indexing: bool = False
    generate_robots: bool = True
    generate_sitemap_index: bool = True
    generate_llms_txt: bool = True
    generate_llms_full_txt: bool = True
    generate_json_ld: bool = True
    generate_book: bool = False
    generate_paper: bool = False
    # A command that judges the paper before the release surfaces render and publish it,
    # run from the repository root when `generate_paper` is on and `docs/paper.md` exists
    # (the vibey repository's is `python scripts/paper_publishability.py check`, the
    # mechanical half of its journal-publishability-criteria skill). A gate that fails
    # fails the docs job, so the paper is not published. Empty declares no gate, which the
    # workflow says out loud rather than passing over. One line: it is rendered into a
    # workflow step.
    paper_gate: str = ""
    # Render LaTeX on the published site: `$...$`/`$$...$$` math (protected from Markdown by
    # pymdownx.arithmatex) and ```latex theorem-like environments, typeset by a pinned,
    # checksummed MathJax served from the site itself rather than a CDN. Off by default,
    # because it turns every `$...$` pair in prose into math.
    math: bool = False
    bottom_nav: bool = True
    author_name: str = "Adam Matthew Steinberger"
    author_url: str = "https://vibewithadam.matthewsteinberger.com"
    # The paper's corresponding-author details. Both are stated in the rendered paper's
    # byline and provenance note when set, and omitted when empty; neither is invented.
    author_email: str = ""
    author_affiliation: str = ""
    # Everything below describes what a repository requires of ITS OWN documentation.
    # A project that installs vibey-gh documents its product, not this tool, so each of
    # these is empty until the repository declares it.
    readme_sections: tuple[str, ...] = ()
    automation_doc: str = InfrastructureGhConfig.DEFAULT_AUTOMATION_DOC
    automation_doc_sections: tuple[str, ...] = ()
    automation_doc_min_words: int = 0
    mermaid_terms: tuple[str, ...] = ()
    mermaid_min_edges: int = 0
    require_provenance: bool = False
    provenance_files: tuple[str, ...] = ("README.md", "docs/index.md")
    google_analytics_id: str = ""
    # Cookie consent for the analytics snippet. When set and a GA4 measurement ID is
    # configured, every published page and the channel-picker index deny analytics
    # storage by default (Google Consent Mode v2) and show an accept/decline banner
    # whose choice is remembered per browser. Off renders the plain gtag snippet,
    # and with no measurement ID nothing renders either way.
    cookie_consent: bool = True
    # --- Search & LLM optimisation for the published site. Every field is optional and
    # generic; the defaults derive from the repository so an unconfigured site still ships
    # complete metadata. ---
    # One or two emoji become a zero-asset SVG favicon (plus apple-touch-icon); an http(s)
    # URL or site-relative path is used verbatim.
    favicon: str = "📘"
    # Social preview image. Empty means GitHub's generated OpenGraph card for the
    # repository, which always exists and stays current.
    og_image: str = ""
    twitter_site: str = ""
    twitter_creator: str = ""
    keywords: tuple[str, ...] = ()
    author: str = ""
    theme_color: str = "#080b14"
    locale: str = "en_US"
    # Google Search Console "HTML tag" verification token — the content value of the
    # meta tag, not the whole tag. Rendered into every published page and the channel
    # index, which is what makes it survive redeploys; an uploaded verification FILE is
    # wiped every time release-surfaces rebuilds the Pages root.
    google_site_verification: str = ""
    # Repository-relative files copied by basename into the Pages root on every
    # release-surfaces deploy — the declared answer to Search Console's "HTML file"
    # verification, which a hand-uploaded file cannot give because the rebuild wipes
    # the Pages root. Empty copies nothing. A declared file that is missing from the
    # checkout fails the deploy rather than publishing without it.
    site_root_files: tuple[str, ...] = ()
    # What the published-site build installs. ProperDocs renders whatever the repository's
    # `properdocs.yml` declares, and a site that declares plugins or markdown extensions
    # cannot build without them — `properdocs` and its theme pull in none of that, so a
    # `--strict` build of a real documentation site fails on the first `mkdocs-gen-files`
    # or `pymdownx.*` it meets. Neither of these can be a default: the packages a site
    # needs follow from its own configuration, which is the adopter's.
    site_requirements: tuple[str, ...] = ()
    site_requirements_file: str = "docs/requirements.txt"
    # The directory holding the governance corpus -- the Constitution, the doctrines, the
    # commandments, the bill of rights and every standing subdoctrine -- relative to the
    # repository root. When set, every channel site publishes it as a Governance section,
    # which makes it chapters of the book, and every page, the channel chooser and llms.txt
    # link it (sub-doctrine 7.b, governance in plain sight). Copied from this single source
    # at build time, never committed twice. Empty publishes nothing.
    governance_source: str = ""
    # Where `vibey-gh corpus-index` writes the index, relative to the repository root; it is
    # shipped beside the site so the published law is integrity-checkable offline.
    corpus_index: str = "corpus-index.json"
    properdocs_version: str = "1.6.7"
    # Funding signage (#198): opt-in per currency, empty defaults — no default address
    # ever ships, because a payment default is one typo away from someone else's wallet.
    funding_bitcoin: str = ""
    funding_monero: str = ""
    funding_ethereum: str = ""
    funding_label: str = "Support this work"

    def __post_init__(self) -> None:
        if "\n" in self.paper_gate or "\r" in self.paper_gate:
            raise ValueError("documentation.paper_gate must be one line")
        for key in ("governance_source", "corpus_index"):
            value = getattr(self, key)
            if value and (
                value.startswith(("/", "~"))
                or ".." in PurePosixPath(value).parts
                or any(char.isspace() or char in "'\"$`\\" for char in value)
            ):
                raise ValueError(
                    f"documentation.{key} must be a repository-relative path without '..',"
                    f" whitespace or shell metacharacters: {value!r}"
                )
        if not self.corpus_index:
            raise ValueError("documentation.corpus_index must not be empty")
        InfrastructureGhConfig._unique_nonempty("documentation.required_files", self.required_files)
        for name, values in (
            ("readme_sections", self.readme_sections),
            ("automation_doc_sections", self.automation_doc_sections),
            ("mermaid_terms", self.mermaid_terms),
            ("provenance_files", self.provenance_files),
        ):
            InfrastructureGhConfig._unique_nonempty(f"documentation.{name}", values)
        for name, threshold in (
            ("automation_doc_min_words", self.automation_doc_min_words),
            ("mermaid_min_edges", self.mermaid_min_edges),
        ):
            if threshold < 0:
                raise ValueError(f"documentation.{name} must not be negative")
        # Payments are irreversible: a malformed address is a configuration ERROR,
        # never rendered. Shape only — it catches truncation, whitespace, and a
        # wrong-field paste; it cannot catch a valid-but-wrong address, which is why
        # the render is verbatim-from-config and every change is a reviewed,
        # fingerprinted commit.
        for name, value, pattern, shape in (
            (
                "funding_bitcoin",
                self.funding_bitcoin,
                r"bc1[ac-hj-np-z02-9]{11,87}|[13][a-km-zA-HJ-NP-Z1-9]{25,34}",
                "bech32 'bc1...' or legacy Base58",
            ),
            (
                "funding_monero",
                self.funding_monero,
                r"[48][1-9A-HJ-NP-Za-km-z]{94}(?:[1-9A-HJ-NP-Za-km-z]{11})?",
                "a 95- or 106-character address starting with 4 or 8",
            ),
            (
                "funding_ethereum",
                self.funding_ethereum,
                r"0x[0-9a-fA-F]{40}",
                "'0x' followed by 40 hex characters",
            ),
        ):
            if value and not re.fullmatch(pattern, value):
                raise ValueError(
                    f"documentation.{name} does not look like a valid address ({shape}): {value}"
                )
        if any(
            Path(value).is_absolute() or ".." in Path(value).parts for value in self.required_files
        ):
            raise ValueError("documentation.required_files must be repository-relative paths")
        InfrastructureGhConfig._unique_nonempty(
            "documentation.site_requirements", self.site_requirements
        )
        # Each requirement is shell-quoted where it is rendered, so ordinary specifier
        # punctuation is safe. A newline is not: it would end the `pip install` line and
        # begin an arbitrary command inside the workflow, so it is refused here rather
        # than quoted away, where the error can still name the field.
        for requirement in self.site_requirements:
            if any(character in requirement for character in "\r\n\x00"):
                raise ValueError(
                    f"documentation.site_requirements entry spans lines: {requirement!r}"
                )
        if self.site_requirements_file:
            path = Path(self.site_requirements_file)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError(
                    "documentation.site_requirements_file must be a repository-relative path"
                )
        if not self.properdocs_version.strip():
            raise ValueError("documentation.properdocs_version must not be empty")
        for name, value in (
            ("model", self.model),
            ("production_label", self.production_label),
            ("preview_label", self.preview_label),
            ("author_name", self.author_name),
            ("author_url", self.author_url),
        ):
            if not value.strip():
                raise ValueError(f"documentation.{name} must not be empty")
        # SEO fields land verbatim in rendered HTML and workflow YAML, so the cheap
        # injections are refused at load time rather than discovered on a published page.
        for name, value in (
            ("favicon", self.favicon),
            ("og_image", self.og_image),
            ("twitter_site", self.twitter_site),
            ("twitter_creator", self.twitter_creator),
            ("author", self.author),
            ("author_affiliation", self.author_affiliation),
            ("theme_color", self.theme_color),
            ("locale", self.locale),
        ):
            if any(ch in value for ch in '<>"\n'):
                raise ValueError(f"documentation.{name} must not contain HTML or quotes")
        # The address lands in a byline and a shell command line: one mailbox, one host,
        # nothing that could close a quote or start a second argument.
        if self.author_email and not re.match(
            r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$", self.author_email
        ):
            raise ValueError(
                f"documentation.author_email must be empty or a plain address: {self.author_email!r}"
            )
        for word in self.keywords:
            if any(ch in word for ch in '<>"\n,'):
                raise ValueError("documentation.keywords entries must be plain words")
        if self.theme_color and not re.match(r"^#[0-9a-fA-F]{3,8}$", self.theme_color):
            raise ValueError("documentation.theme_color must be a hex colour like #080b14")
        if self.google_site_verification and not re.match(
            r"^[A-Za-z0-9_-]{1,128}$", self.google_site_verification
        ):
            raise ValueError(
                "documentation.google_site_verification must be the bare token from the "
                "HTML-tag method (the content= value), not the whole tag"
            )
        InfrastructureGhConfig._unique_nonempty(
            "documentation.site_root_files", self.site_root_files
        )
        for entry in self.site_root_files:
            if (
                entry.startswith(("/", "~"))
                or ".." in PurePosixPath(entry).parts
                or any(char.isspace() or char in "'\"$`\\" for char in entry)
            ):
                raise ValueError(
                    "documentation.site_root_files entries must be repository-relative paths"
                    f" without '..', whitespace or shell metacharacters: {entry!r}"
                )
        basenames = [PurePosixPath(entry).name for entry in self.site_root_files]
        if len(set(basenames)) != len(basenames):
            raise ValueError(
                "documentation.site_root_files entries must have unique file names:"
                " each is copied by basename into the Pages root"
            )
        if (
            self.google_analytics_id
            and not InfrastructureGhConfig.GOOGLE_ANALYTICS_ID_PATTERN.match(
                self.google_analytics_id
            )
        ):
            raise ValueError(
                "documentation.google_analytics_id must be empty (disabled) or a GA4 "
                f"measurement ID matching 'G-<alphanumeric>': {self.google_analytics_id!r}"
            )
