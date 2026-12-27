# 0139 — A run request names a profile the loop service declares, and never sets an environment

**Status:** proposed — needs operator ratification; merging this record ratifies it · **Date:** 2026-12-27 ·
**Cites:** proposed sub-doctrine 8.l, sub-doctrines 8.c, 10.f, 12.c, 12.h ·
**Related:** ADR-0016, ADR-0046, ADR-0070, ADR-0079 ·
**Issue:** [#381](https://github.com/the-vibey-project/vibey/issues/381) ·
**Amends:** ADR-0044 §13, *Security impact*

**Bottom line:** a run sent over the bus may name a profile that the loop service itself declares,
with the digest of what the project expects that profile to hold. The message still sets no
environment variable, image or policy.

## Context

ADR-0044 §13 ruled that a session's environment comes from the loop service's own configuration and
never from a message. A run request therefore carried nothing about the project, so service mode
refused a project that declares `[isolation]` or `[engine_environment]`, and gave BUILD sessions no
web access. On 2026-12-27 the operator was asked whether to amend that rule, so that a request can
name a profile declared on the service side, and answered yes.

## Decision

1. The loop service's configuration declares profiles as `[loop_services.profiles.<name>]`, each
   holding an `isolation` table and an `engine_environment` table in the shape a project declares
   them. A malformed profile stops the service when it is composed.
2. A project names one with `[loop_profile] name = "<name>"`. `vibey new` copies it.
3. A run request carries the name and a SHA-256 digest of the project's `isolation` and
   `engine_environment` in canonical JSON. The service rejects a name it does not declare, and a
   digest that differs from its own profile's. It applies its own declaration, never the request's.
4. A project that declares a protection and names no profile is refused when the worker is composed.
5. **Web access.** A request carries the path of the run's web token file, or one of the fixed
   reasons the session has none. The service accepts a path only inside its own run snapshots, and
   takes the hub's address from the hub it finds itself. The token never crosses the bus.
6. `container` isolation wraps every spawn, probes included. `vm` wraps runs that have a run
   directory, and command sessions stay on the host, as in an in-process worker.

## Security impact

Anyone who can publish to the loop queues could already start an engine run. With profiles they can
also choose which declared profile it gets, or none. None is what every run got before, so no
publisher gains an environment the service did not already give. They cannot add a variable, name an
image, widen an egress list, name a hub address or point the service at a file outside its run
snapshots. The service also refuses a run whose `.vibey` folder leaves the worktree through a link.
Broker credentials remain the boundary, as ADR-0044 says.

## Consequences

- A project's protections are declared twice, in the project and in the service. The digest makes a
  drift a refused run rather than a weaker one.
- A project created by the Kubernetes operator cannot name a profile yet: the `VibeyProject`
  resource has no field for it, so such a project with `engineEnvironment` is refused in service mode.
- **Service mode does not become the default with this record.** Nothing on an ordinary install
  starts the two loop services: `vibey up` and the user-level units run a worker only, and the chart
  ships no enabled sovereign seat. A default that needs them would leave a fresh install with a
  worker that nothing serves.

## Alternatives rejected

- **Send the environment in the request.** It lets any publisher set a session's environment.
- **Send the profile name without a digest.** A profile that had drifted from the project would run
  the project with less protection than it declares, and say nothing.
- **Let the service read the project's record.** A loop service holds no database credentials.
