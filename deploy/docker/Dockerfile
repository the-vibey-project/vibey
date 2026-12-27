# vibey worker/server image.
#
# Two stages so the runtime layer carries no build toolchain and no uv:
# a compromised engine session running inside a worker should not find a
# compiler or a package manager waiting for it. The base image's own pip
# is removed below for the same reason. CI asserts every part of this,
# because a property stated only in a comment is one careless refactor
# away from silently lapsing -- pip was in fact present until the check
# was written.
#
# Both stages use /app as WORKDIR deliberately. `uv sync` installs the
# project in editable mode, so the venv holds an absolute path back to
# the source tree; building under /src and copying to /app would leave
# that pointer dangling. Same path in both stages, no rewriting needed.
#
# Migrations ship in the image because the worker applies them at startup,
# so a chart install never depends on someone running SQL by hand first.
# They are package data of `vibey` (src/vibey/infrastructure/engine/db/migrations/),
# so the `COPY src/vibey/` below carries them and the worker reads them
# there, exactly as an installed wheel does. /app/migrations is a symlink to
# that directory, kept so the path the image has always offered still lists
# them -- one copy of the SQL, two names for it.
#
# One vendor engine binary ships too: `codex`, which codexloop drives. It is
# upstream's static musl build, verified by digest in the build stage and
# copied into the runtime stage alone -- no Node, no npm, no installer. CI
# asserts that as well: `codex --version` prints the pinned version, and
# neither node nor npm is on PATH.

FROM ghcr.io/astral-sh/uv:0.9-python3.12-bookworm-slim@sha256:e5b65587bce7de595f299855d7385fe7fca39b8a74baa261ba1b7147afa78e58 AS build

# The context-engine release is temporarily locked to an immutable Git commit
# until it has a newly versioned wheel. Git remains confined to this disposable
# build stage; only the resolved virtual environment is copied into runtime.
# curl is here for the codex fetch below and, like git, never leaves this stage.
RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

# codex, the vendor CLI codexloop drives (`codex exec`, `codex app-server`), as
# upstream's static musl build: one self-contained executable, where the npm
# package would have brought Node and npm into the runtime layer -- the very
# package manager this image exists not to carry.
#
# Pinned by version and by the sha256 of each architecture's release tarball.
# Before those digests were written here they were checked two independent
# ways: each is the digest GitHub records for the asset
# (`gh api repos/openai/codex/releases/tags/rust-v<version>`, assets[].digest)
# and was recomputed over a fresh download; and the binary inside each tarball
# hashes to the entry OpenAI's release workflow
# (.github/workflows/rust-release.yml at that tag) signed into Rekor -- the
# `.sigstore` bundle published beside the asset, verified with sigstore-python
# against that workflow identity. LICENSE and NOTICE come from the same tag,
# digest-pinned too, because Apache-2.0 asks for both to travel with the binary.
#
# `dpkg --print-architecture`, not TARGETARCH: cluster-smoke builds with the
# classic builder (DOCKER_BUILDKIT=0), which never sets TARGETARCH, and dpkg
# reports the architecture this stage really runs as, emulated or not.
#
# Placed before the dependency layer so it caches across every source change.
# To bump, change CODEX_VERSION and every digest together; a stale digest
# fails the build here, at `sha256sum -c`, and never later.
ARG CODEX_VERSION=0.154.0
ARG CODEX_SHA256_AMD64=d7e18b2597ae8f242f5f31ee9e90deef48dbc9edd634d9868fb6435d08c07f02
ARG CODEX_SHA256_ARM64=583b48df32804213bdcd338c2e5adb06b34340821fa757a726cc0a524fa33c27
ARG CODEX_LICENSE_SHA256=d17f227e4df5da1600391338865ce0f3055211760a36688f816941d58232d8dc
ARG CODEX_NOTICE_SHA256=9d71575ecfd9a843fc1677b0efb08053c6ba9fd686a0de1a6f5382fd3c220915
RUN set -eu; \
    arch="$(dpkg --print-architecture)"; \
    case "$arch" in \
      amd64) triple=x86_64-unknown-linux-musl; sha="$CODEX_SHA256_AMD64" ;; \
      arm64) triple=aarch64-unknown-linux-musl; sha="$CODEX_SHA256_ARM64" ;; \
      *) echo "no pinned codex build for $arch" >&2; exit 1 ;; \
    esac; \
    tag="rust-v${CODEX_VERSION}"; \
    mkdir -p /opt/codex/bin /opt/codex/share /tmp/codex; \
    cd /tmp/codex; \
    curl --proto '=https' --tlsv1.2 --retry 5 --retry-delay 10 -fsSL -o codex.tar.gz \
      "https://github.com/openai/codex/releases/download/${tag}/codex-${triple}.tar.gz"; \
    curl --proto '=https' --tlsv1.2 --retry 5 --retry-delay 10 -fsSL -o LICENSE \
      "https://raw.githubusercontent.com/openai/codex/${tag}/LICENSE"; \
    curl --proto '=https' --tlsv1.2 --retry 5 --retry-delay 10 -fsSL -o NOTICE \
      "https://raw.githubusercontent.com/openai/codex/${tag}/NOTICE"; \
    printf '%s  %s\n' \
      "$sha" codex.tar.gz \
      "$CODEX_LICENSE_SHA256" LICENSE \
      "$CODEX_NOTICE_SHA256" NOTICE \
      | sha256sum -c -; \
    tar -xzf codex.tar.gz "codex-${triple}"; \
    install -m 0755 "codex-${triple}" /opt/codex/bin/codex; \
    install -m 0644 LICENSE NOTICE /opt/codex/share/; \
    cd /; \
    rm -rf /tmp/codex

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

# Dependency layer first: the lockfile changes far less often than source,
# so this caches across almost every rebuild.
COPY pyproject.toml uv.lock README.md ./
# No workspace member is needed here any more. It used to be: `vibey[skills]` required
# `vibey-skills`, uv had to BUILD that member to satisfy it, and the sync failed with
# "Distribution not found" without the subtree. Since ADR-0115 there is no workspace
# member at all -- every family package is a package of this wheel -- so `--no-install-project` resolves third-party dependencies alone and this
# layer caches on the lockfile by itself.
# --extra operator: the same image serves the worker and the operator
# Deployment, so kopf has to be present. --extra skills is now an empty compatibility
# alias (the context compiler ships in the wheel); the flag stays because removing it
# would be a silent behaviour change to every chart and script that passes it.
RUN uv sync --frozen --no-install-project --no-dev --extra operator --extra skills

# What the wheel is built from (ADR-0115: one package, one wheel). `src/vibey/` is every
# context of every layer, and the build demands exactly the other paths
# `[tool.hatch.build.targets.wheel.force-include]` names -- the plugins tree, its packaged
# manifest and vibey-gh's five release assets -- so the list is those and no further: a missing
# one fails the build outright ("Forced include not found"). Tests, the rest of docs/ and the
# scripts stay out of a runtime image that could not execute any of them.
#
# tests/meta/test_shipped_trees_are_reachable.py binds this list to the pyproject, so adding a
# force-include without a COPY line fails in CI rather than in the `image` job's build log.
COPY src/vibey/ ./src/vibey/
COPY plugins/ ./plugins/
COPY packaging/marketplace.packaged.json ./packaging/
COPY docs/stylesheets/vibey.css ./docs/stylesheets/
COPY docs/javascripts/channel.js ./docs/javascripts/
COPY docs/javascripts/math.js ./docs/javascripts/
COPY docs/javascripts/analytics.js ./docs/javascripts/
COPY docs/javascripts/consent.js ./docs/javascripts/
# The image installs the project EDITABLE, so the shipped marketplace vibey locks
# (`bootstrap.loops_shipped_root()`) is the repository root's manifest beside `plugins/`
# (SP-LOOPS Phase 3c). The image contract step "the shipped marketplace is found" asserts the
# lookup and its plugin count.
COPY .claude-plugin/marketplace.json ./.claude-plugin/
RUN uv sync --frozen --no-dev --extra operator --extra skills


# The runtime Python minor version MUST equal the build stage's (the `uv` image above carries
# Python 3.12): the virtualenv built there is copied into this stage and only works under the
# interpreter that made it. tests/meta/test_container_python_versions_agree.py holds the two
# together, and .github/dependabot.yml stops Dependabot moving this tag's minor version.
FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS runtime

# tini is here for one reason, and it is not tidiness. Linux discards a signal sent to
# PID 1 while its disposition is still SIG_DFL, so whatever runs as PID 1 must have its
# handlers installed before the orchestrator can possibly signal it. A Python process
# cannot meet that bar: interpreter start and imports take hundreds of milliseconds on a
# cold container, and measured on minikube a pod was deleted ~600ms after its container
# started -- inside that window. The signal was not delivered late, it was discarded, and
# the worker then sat out its full 7200s grace period claiming jobs nobody wanted.
#
# tini is ready in microseconds and forwards to the child, which turns an unwinnable race
# into an ordinary one: SIGTERM during boot terminates a worker that has claimed nothing,
# which is both correct and prompt; SIGTERM after boot is drained gracefully.
#
# Git is independently a genuine runtime dependency: BUILD phase work happens
# in real git worktrees the worker creates itself.
RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates tini \
    && rm -rf /var/lib/apt/lists/*

# python:slim ships a system pip that this image never uses -- everything
# runs from /app/.venv, which uv built without one. Left in place it is
# the single package manager a compromised session could actually reach:
# uid 10001 owns a writable $HOME, so `pip install --user` would succeed.
# apt-get stays, since it installs git above, and is inert by comparison
# -- it needs root, and the chart runs the pod non-root with
# allowPrivilegeEscalation false.
RUN rm -rf /usr/local/bin/pip /usr/local/bin/pip3 /usr/local/bin/pip3.* \
           /usr/local/lib/python3.12/site-packages/pip \
           /usr/local/lib/python3.12/site-packages/pip-*.dist-info

# Non-root by default. The worktree volume is chowned to this uid in the
# chart; nothing in the image itself needs write access to /app.
RUN useradd --create-home --uid 10001 vibey

WORKDIR /app
COPY --from=build /app/.venv /app/.venv
COPY --from=build /app/src /app/src
COPY --from=build /app/.claude-plugin /app/.claude-plugin
# The shipped marketplace's plugin folders sit at the repository root beside its manifest, so the
# runtime image carries them as the repository does (the Image contract step checks every one).
COPY --from=build /app/plugins /app/plugins
RUN ln -s /app/src/vibey/infrastructure/engine/db/migrations /app/migrations

# The codex executable alone, plus the license and notice it ships under.
# Nothing it was fetched with -- curl, the tarball -- follows it here.
COPY --from=build /opt/codex/bin/codex /usr/local/bin/codex
COPY --from=build /opt/codex/share/ /usr/share/doc/codex/

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

USER vibey

# No default subcommand: the chart's worker and server Deployments supply
# their own args, and an image that silently starts a worker is a footgun
# when someone runs it just to inspect the filesystem.
# `-g` forwards to the whole process group, so an engine subprocess the worker started is
# signalled too rather than being orphaned onto init.
ENTRYPOINT ["/usr/bin/tini", "-g", "--", "vibey"]
CMD ["--help"]
