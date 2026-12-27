---
description: Partly, and not yet for production; vibey's opt-in OpenStack or Azure stages keep no cloud credential, act as your own CLI identity, and change nothing until you consent, but no real-cloud run is proven yet.
---

# Can an AI agent deploy my software without holding cloud secrets?

**Short answer:** partly, and not yet for production; vibey's opt-in OpenStack or Azure stages
keep no cloud credential, act as your own CLI identity, and change nothing until you consent,
but no real-cloud run is proven yet.

> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** For anyone weighing an agent that deploys. Rehearse with the
> default in-memory adapter, then opt in at review, consent in writing, and run
> `vibey worker --cloud cli` with your cloud CLI signed in. The rehearsal takes minutes. The
> target is self-hosted OpenStack unless `[deploy]` in `vibey.toml` says `target = "azure"`.

## How it works without a key

vibey stores no cloud credential and refuses to change anything without your written consent. It
runs the `openstack` or `az` command as whoever that CLI is signed in as, with all that
identity's rights. So sign in as an identity limited to the one place you mean to deploy to.
Consent names that place, not the work: it does not list what will be built or what it will cost.

## Steps

**1. Rehearse with nothing real.** A worker deploys to an in-memory adapter by default
(`vibey worker --cloud memory`). Run the whole path this way first
([`vibey worker`](../../reference/cli.md#vibey-worker)).

**2. Opt in at the end of review.** After you accept a review, vibey asks whether to deploy.
`local_only` records the choice and finishes with no deployment job
([ADR-0014](../../architecture/decisions/0014-optional-visual-design-and-deployment-opt-in.md)).

```bash
vibey gates
vibey answer GATE_ID --choice deploy
```

**3. Answer the deployment interview with real values.** `--choice accept_defaults` fills
visible placeholders such as `default-tenant`, which only the in-memory adapter accepts.

```bash
vibey answer GATE_ID --raw '{"tenant_id": "…", "subscription_id": "…",
  "resource_group": "rg-my-app", "environment": "dev", "region": "RegionOne"}'
```

On OpenStack, `tenant_id` is the Keystone project, `subscription_id` the `clouds.yaml` entry and
`resource_group` the Heat stack name. On Azure they mean what their names say.

**4. Consent, explicitly.** The specification gate defaults to `reject`, and no flag sends
consent ([how each gate is answered](../../reference/cli.md#how-each-kind-of-gate-is-answered)):

```bash
vibey deploy inspect     # the specification and its scope digest
vibey answer GATE_ID --raw '{"verdict": "accept", "explicit_mutation_authorized": true}'
```

Consent is stored with a SHA-256 digest of the target scope, and every mutating call checks
that digest again before it runs.

**5. Sign in, then run a real worker.**

```bash
export OS_CLOUD=my-cloud    # OpenStack: the clouds.yaml entry; on Azure run `az login` instead
vibey worker --cloud cli
vibey deploy status         # phase, endpoints and verification state
```

The worker first checks the sign-in (`openstack token issue` or `az account show`) and exits if
it fails. Each command's environment comes from a short allow-list, so no vibey or database
secret reaches it
([OpenStack](https://github.com/the-vibey-project/vibey/blob/develop/src/vibey/infrastructure/engine/services/open_stack_cli_subprocess_executor.py),
[Azure](https://github.com/the-vibey-project/vibey/blob/develop/src/vibey/infrastructure/engine/services/az_cli_subprocess_executor.py)).

`vibey deploy plan` queues an evaluation of the changes (cost is not estimated), and
`vibey deploy cancel` and `rollback` queue jobs a worker runs
([`vibey deploy`](../../reference/cli.md#vibey-deploy)).

## Which clouds are real

Self-hosted OpenStack (the default, through Heat) and Azure have working adapters. AWS has only
a contract-testing stub
([`in_memory_aws_client_adapter.py`](https://github.com/the-vibey-project/vibey/blob/develop/src/vibey/infrastructure/engine/services/in_memory_aws_client_adapter.py)),
GCP has none, and [ADR-0095](../../architecture/decisions/0095-opentofu-is-the-infrastructure-as-code-tool-for-aws.md),
which picks OpenTofu for AWS, is proposed.

vibey's own releases show publishing with nothing stored: PyPI uploads use trusted publishing,
a short-lived token issued to the workflow run
([`vibey-engine.yml`](https://github.com/the-vibey-project/vibey/blob/develop/.github/workflows/vibey-engine.yml)).

## The evidence

| Claim | Where it is proved |
|---|---|
| No mutation without digest-bound consent | `test_mutations_are_refused_without_digest_bound_consent` in [`test_az_cli.py`](https://github.com/the-vibey-project/vibey/blob/develop/tests/infrastructure/azure/test_az_cli.py) and [`test_openstack_cli.py`](https://github.com/the-vibey-project/vibey/blob/develop/tests/infrastructure/openstack/test_openstack_cli.py) |
| `az` sees none of the worker's secrets | `test_a_real_az_process_sees_none_of_the_workers_secrets`, in `test_az_cli.py` |
| Deployment is opt-in and declining finishes locally | [ADR-0014](../../architecture/decisions/0014-optional-visual-design-and-deployment-opt-in.md) |
| What the consent digest covers | [`azure_target_scope.py`](https://github.com/the-vibey-project/vibey/blob/develop/src/vibey/domain/engine/services/azure_target_scope.py) |

## Limits

- **Not proven against a real cloud.** The offline path is tested end to end with fakes; no
  real-OpenStack or real-Azure run is recorded
  ([implementation plan, 10.13](https://github.com/the-vibey-project/vibey/blob/develop/docs/plans/implementation-plan.md)).
- **No workload identity or OIDC.** ADR-0013's
  [safety model](../../architecture/decisions/0013-deployment-is-a-three-phase-stage-set.md#safety-model)
  calls for Entra workload identity; none is built.
- **Consent covers a scope, not a plan.** The digest covers tenant, subscription, resource group
  and environment, plus provider and region outside Azure. It leaves out size, cost limit and
  image.
- **It ships a stock image, not yours.** OpenStack gets Zun containers from a Heat template
  (default `nginx:stable`); Azure gets a Container App from an ARM template with a sample image.
  The specification's identity and cost fields are recorded, not enforced.
- **Chat cannot opt you in.** "Deploy or stay local" needs the `spend` scope, like every gate
  that costs money, so an LLM over MCP or ACP cannot answer it
  ([SECURITY.md](https://github.com/the-vibey-project/vibey/blob/develop/SECURITY.md)).
- **Other parts of vibey do hold secrets.** Operational surfaces such as OpenBao take tokens
  from `vibey.toml` or `VIBEY_*` variables
  ([configuration](../../reference/configuration.md#operational-surface-environment-variable-overlay)).

## When it goes wrong

| You see | It means | Do this |
|---|---|---|
| The worker exits before claiming work with `--cloud cli` | The CLI sign-in check failed | Set `OS_CLOUD` or run `az login`, then start it again |
| A real deploy refuses `default-tenant` | You accepted the placeholders | Answer step 3 with real identifiers |
| A mutation is refused for consent | No consent, or the scope changed after it | Re-run step 4 for the scope you mean |

## Where next

- [ADR-0013](../../architecture/decisions/0013-deployment-is-a-three-phase-stage-set.md): the
  three deployment phases and the safety model they are built toward.
- [The six-phase machine](../../paper.md#the-six-phase-machine), in the research paper.

## Say it in one line

vibey's deploy stages keep no cloud key, act as your own CLI login, and change nothing without written consent, but no real-cloud run is proven yet.

## Improve this guide

The limits above are the roadmap, and each is a real contribution: a `what-if` before
consent, workload identity, a first recorded real-cloud run. Smaller fixes to this page
count too. It is
[`docs/guides/outcomes/deploy-without-storing-secrets.md`](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/outcomes/deploy-without-storing-secrets.md);
[your first hour](https://github.com/the-vibey-project/vibey/blob/develop/CONTRIBUTING.md#your-first-hour)
takes you from a fork to a pull request, and [an issue](https://github.com/the-vibey-project/vibey/issues/new/choose)
is the place to propose the larger ones.
