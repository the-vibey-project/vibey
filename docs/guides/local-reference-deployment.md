---
description: The fully local reference deployment of vibey, with Forgejo, Ollama and the self-hosted surfaces on Arch Linux, and what of it has not yet been proven.
---

# The fully local reference deployment

> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** This is the shape of a vibey installation that needs no cloud:
> Arch Linux (sub-doctrine 8.h), Forgejo as the forge, GPT-OSS 20B on Ollama as the model, and
> vibey's self-hosted surfaces on your own cluster. **It has not been run end to end.** No Arch
> Linux proof run is recorded, and vibey-gh's managed workflows are not yet rendered for Forgejo
> Actions. Use it as the target, not as a verified procedure.

## The parts

| Part | Choice | Where it is described |
|---|---|---|
| Operating system | Arch Linux (8.h) | not covered here |
| Forge | Forgejo (8.b), `[platform] kind = "forgejo"`, which is the default | [Run the self-hosted surfaces](self-hosted-surfaces.md) |
| Model | GPT-OSS 20B on Ollama, `gptossloop` switched on | [Local models with Ollama](local-models-ollama.md) |
| Queue and ledger | PostgreSQL 14 or later | [Install](install.md) |
| Other surfaces | the Helm chart's self-hosted set | [Kubernetes](kubernetes.md), [Self-hosted surfaces](self-hosted-surfaces.md) |

## The order to set it up

1. Install vibey and PostgreSQL: the [install guide](install.md).
2. Install Ollama, pull the model and set `VIBEY_FEATURE_GPTOSSLOOP=1`: the
   [local models guide](local-models-ollama.md). Set `VIBEY_OLLAMA_URL` if Ollama is not on this
   machine.
3. Deploy the self-hosted surfaces, which include Forgejo: the
   [surfaces guide](self-hosted-surfaces.md). Read its list of what the chart does not set up
   before you let anyone else reach the cluster.
4. Create your user and repository on Forgejo, then declare the forge in `.vibey-gh.toml`:

   ```toml
   [platform]
   kind = "forgejo"
   host = "forgejo.local"
   repository = "owner/name"
   ```

5. Keep the paid engines out: run the worker with `--engines gptossloop` and
   `--provider gptossloop`.

## What is not proven or not built

| Gap | Tracked in |
|---|---|
| A run of this page on an Arch Linux machine | [#1581](https://github.com/the-vibey-project/vibey/issues/1581) |
| Managed workflows for Forgejo Actions (the design is proposed, not ratified) | [#1578](https://github.com/the-vibey-project/vibey/issues/1578) |
| Review, merge, promote and release on a real Forgejo | [#1579](https://github.com/the-vibey-project/vibey/issues/1579) |
| The review runner is macOS only | [Sovereign review runner](../runbooks/sovereign-review-runner.md) |
