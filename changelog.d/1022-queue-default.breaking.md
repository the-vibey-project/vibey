**`queue` is now the default surface transport (sub-doctrine 8.f, #1022, #1023).** Surfaces
default to their lanes; a process with surfaces configured and no lanes running fails its first
surface call with `SurfaceLaneUnavailable`, naming `vibey surface serve <name>`;
`VIBEY_SURFACES_TRANSPORT=direct` restores in-process surfaces with a warning that 8.f is not held.

Before upgrading an existing install:

- Name a broker: `VIBEY_BUS_AMQP_URL` or `[bus] amqp_url`. Without one, every command that opens
  the application fails at start. `vibey install --rabbitmq` installs one on Arch Linux and macOS.
- Run the lanes: `vibey surface serve --all` (the chart renders them itself).
- Supervised services: add `VIBEY_BUS_AMQP_URL` to their environment file; `vibey acp` waits to
  load the worker until it is there.
- Helm: the release needs `surfaces.rabbitmq.enabled` or `broker.existingSecret`, or
  `surfaceLanes.transport=direct`.
- No new cache is required: Valkey is used only where `[cache]` is configured.
