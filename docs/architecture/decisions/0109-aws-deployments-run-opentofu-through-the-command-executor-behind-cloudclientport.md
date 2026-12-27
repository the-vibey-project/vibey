# 0109 — AWS deployments run OpenTofu through the command executor, behind `CloudClientPort`

**Status:** proposed · **Date:** 2026-12-19 · **Cites:** sub-doctrines 7.c, 8.a, 8.b, 8.g, 8.h, 10.e, 10.f, 12.c · **Related:** ADR-0013, ADR-0016, ADR-0042, ADR-0043, ADR-0095 · **Amends:** `docs/runbooks/expansion/03-multicloud-aws-gcp.md` (its CloudFormation plan; the runbook is not edited here) · **Evidence:** the design spike `docs/plans/qwenstorm-3.0.0/specs/gap-spike-aws-iac.md` (issue #517), read at `develop` 6e4af1865 on 2026-12-19

**Owes:** nothing as conduct. The rules it applies are ratified (8.b names AWS the paid cloud and requires a relay through the sovereign host); this record decides mechanism (ADR-0020). Decision 1 follows ADR-0095, which is itself still proposed, so it stands or falls with that record. Decisions 2 to 11 are **recommendations awaiting the operator's merge**; where a choice is a matter of taste or money rather than fact, it says so.

## Context

Sub-doctrine 8.b makes AWS the cloud that an unnamed paid declaration reaches: declared-only, and relayed through the sovereign host instead of replacing it. Nothing real implements that today.

What exists on `develop` (verified 2026-12-19):

- `CloudClientPort` (`src/vibey/application/interfaces/azure.py`) with four verbs: `discover_environment`, `execute_plan`, `get_resource_status`, `delete_resource`. Its one real implementation is `src/vibey/infrastructure/azure/az_cli.py`, which runs `az` through a per-tool executor whose child environment is built from a declared allow-list, never copied from the worker's.
- `InMemoryAWSClientAdapter` (`src/vibey/infrastructure/aws/adapter.py`): a deterministic stub with no subprocess and no real call. It is not wired into `bootstrap.py` or the CLI. This corrects the spike's "there is no AWS adapter at all": a test double exists, a real adapter does not.
- `AzureTargetScope` (`src/vibey/domain/deployment.py`) carries `tenant_id`, `subscription_id`, `resource_group`, `environment`, `region`, `provider` (default `"openstack"`) and `tags`. `digest()` is already provider-first, so a consent given for one cloud cannot be replayed on another.
- `DeployConfig(enabled, target="openstack", iac="bicep")` (`src/vibey/domain/config.py`). `target` is a free string; there is no per-target map and no `[deploy.aws]` table.
- `SecretsPort` (`get_secret`, `set_secret`) with OpenBao and in-memory implementations.
- The family's SigV4 signer in `src/vibey/infrastructure/blob/garage.py` is private and S3-only.

What does **not** exist yet, and is owned by open issues, not decided here: `CloudPlanPreviewPort` (#506), `CloudClientSelector`, `ScopeProviderMismatchError`, `DEPLOY_IAC_BY_TARGET` and `DEPLOY_REGION_BY_TARGET` (#330), any OpenStack adapter (#331), `AwsCredentialSource` (#493), any `[tool.vibey.test_isolation]` table (#402), and any AWS test under `tests/live/`. Where a decision below depends on one of these, it names the issue and, if the issue's spec changes, the spec file wins over this record.

## Decision

### 1. The tool is OpenTofu

By ADR-0095 (ruling #668, item 5): OpenTofu, MPL-2.0 (8.a's freer-licence tie-breaker), which unlike CloudFormation and the CDK does not leave AWS holding the deployment's state. This record does not weigh the three tools again. ADR-0095 states the cost: the family has no OpenTofu code, so 10.e is not met, and the operator accepted that. Homebrew lists `opentofu` stable 1.13.11, `License: MPL-2.0` (checked 2026-12-19).

### 2. Transport: `tofu` through the command executor, with the `aws` CLI for identity only

`tofu` does the deployment work. The `aws` CLI is used for two read-only calls that OpenTofu cannot make for us: `aws sts get-caller-identity` (preflight and the account check in decision 3) and a status read on the running service (decision 5). Both run through an executor of the shape `az_cli.py` already has: one executor per tool, refusing any other `argv[0]`, with a child environment built from a declared allow-list and never from the worker's (so `VIBEY_PG_URL` and the model-endpoint keys never reach a CLI that loads plugins).

Direct signed HTTPS is **rejected**: the family's signer is S3-only and private, OpenTofu's provider already signs every AWS call, and re-implementing SigV4 for ECS, ELB and ACM would be new, security-sensitive code with nothing gained. Cost of the chosen path: two binaries to install (8.h) and a scripted executor in tests, which is how the Azure adapter is tested.

Packages: Homebrew `opentofu` 1.13.11 and `awscli` 2.44.1 (2026-12-19). **The Arch Linux package names and versions are not verified in this record** (it was written on macOS); the implementing lane records them from `pacman -Si` and the AUR helper's `-Si`, with the date (10.f).

### 3. Scope mapping and validation

| `AzureTargetScope` field | On AWS |
|---|---|
| `provider` | `"aws"` |
| `subscription_id` | the 12-digit AWS account id, checked against `aws sts get-caller-identity` before any mutation (SD-01 §2: an account is a counterparty, unverified until checked) |
| `tenant_id` | **recommendation:** the same account id (a single-account deployment has no other tenant); an AWS Organizations id is the alternative if the operator runs a multi-account organisation. **Operator ruling.** |
| `resource_group` | the OpenTofu workspace name and the name prefix of every resource |
| `region` | the provider's `region` |
| `environment` | a tag, `vibey:environment` |
| `tags` | merged into the provider's `default_tags` |

`DeploymentSpec.validate()` today checks only non-empty strings. It gains an `aws` branch: account id matches `^\d{12}$`, region matches the AWS shape (`^[a-z]{2}(-[a-z]+)+-\d$`), `resource_group` matches `^[a-z0-9][a-z0-9-]{0,31}$` (it prefixes names with length limits). A mismatch is a refusal before any subprocess runs. Because `digest()` already leads with `provider`, consent cannot cross clouds; the adapter additionally refuses a scope whose provider is not `aws` (the `ScopeProviderMismatchError` of #330, which does not exist yet).

### 4. Container topology

`service_type = "container_app"` becomes **ECS on Fargate** (the shape runbook 03 already names), with an Application Load Balancer when `ingress_enabled` is true. App Runner is simpler (no VPC, a managed TLS name) but its availability to new accounts must be confirmed before it is chosen, and this record cannot confirm it; it is an alternative, not the recommendation.

| `TopologyConfig` | Maps to |
|---|---|
| `instances` | the ECS service's `desired_count` |
| `ingress_enabled` | an ALB, a target group and an HTTP listener; false means no load balancer and no public address |
| `tls_enabled` | an ACM certificate and an HTTPS listener. ACM needs a domain: with `tls_enabled = true` and no `[deploy.aws] domain` (a Route 53 hosted zone the account controls), the plan is **refused**, never improvised to HTTP |
| `sku` | the Fargate CPU and memory pair; one named default (the smallest valid pair), anything else must be in a declared table |
| network | a VPC the stack creates (two availability zones, public subnets only). Tasks get public IPs so that no NAT gateway, which bills hourly, is created; the cost is a wider exposure, which the security group closes to the load balancer. A private-subnet variant is a later, costed option. The account's default VPC is never used. |
| image | required in the spec; there is no default image for a real deployment. A hello-world image is the live test's own fixture (decision 10). |

Anything else (`service_type` other than `container_app`, `iac_provider` other than `opentofu`) raises, as `arm.py` does: unsupported shapes are refused, never improvised.

### 5. The command table

All commands run with `-input=false -no-color` and a per-deployment working directory under the project's state directory, never under a volatile path (ADR-0057). The working directory holds the rendered configuration; the state does not live there (decision 8).

| Verb | argv | Success | Non-zero exit means |
|---|---|---|---|
| preflight | `aws sts get-caller-identity --output json`; `tofu version -json` | JSON with `Account`; JSON with `terraform_version` | identity: no usable credentials (the login hint is decision 7); tofu: not installed |
| `discover_environment` | `aws sts get-caller-identity`; then `tofu -chdir=<dir> workspace list` and, if the workspace exists, `tofu -chdir=<dir> show -json` | account, ARN; existing resources from the state's `values.root_module` | identity or backend unreachable: `Unknown`, never `Failed` |
| `preview_plan` (#506) | `tofu -chdir=<dir> plan -json -out=<plan>` | one JSON line per event; the `resource_changes` entries map to `NormalizedResourceChange` (create, update, delete, replace) | the plan could not be computed: the preview fails closed and no apply is offered |
| `execute_plan` | `tofu -chdir=<dir> init`; `tofu workspace select -or-create <resource_group>`; `tofu plan -out=<plan>`; then `tofu apply <plan>` | `outputs` from `tofu output -json`; state `Succeeded` | `Failed`, with stderr redacted before it reaches the ledger (7.c) |
| `get_resource_status` | `tofu show -json` for presence; `aws ecs describe-services --cluster <c> --services <s>` for `runningCount` against `desiredCount` | present and running equals desired: `Succeeded` and healthy; running below desired: `Running`; present but failed events: `Failed`; state unreadable: `Unknown` | a missing service is `Unknown`, not a crash |
| `delete_resource` | `tofu destroy -target=<address> -auto-approve` after a fresh consent check | resource gone from state | a resource that is already absent returns without error (idempotent under replay) |

Applying a **saved plan file** is deliberate: what the operator's consent covered is exactly what is applied, which is ADR-0013's "what-if before mutation". `execute_plan` re-verifies the consent against the scope digest at the last boundary, as the Azure adapter does, before any `apply` or `destroy` argv is built. Replay safety: `apply` over a keyed workspace with unchanged configuration reports no changes, so a job that died and was re-run converges; this is the idempotency non-negotiable (a lease expiring and another worker picking the job up).

### 6. Credentials

- **Source.** Credentials come from `SecretsPort`, injected into the child environment by the executor (#493's `AwsCredentialSource` and credentialed executor are the lane for this). There is **no ambient `AWS_PROFILE`** and no reading of `~/.aws`: an ambient identity is unverifiable and differs between the operator's shell and a worker.
- **Long-lived keys** are refused unless the operator declares `[deploy.aws] allow_long_lived_keys = true`, following ADR-0013's "do not create or store client secrets". The recommended form is short-lived: a role assumed with a session token, whose source credentials live only in `SecretsPort`.
- **Ledger.** No credential is written to the ledger; every redaction is itself recorded (7.c).
- **`[deploy.aws]` keys** (12.c: each a key with a default, none hard-coded): `account_id` (required), `region`, `domain` (empty: no TLS), `allow_long_lived_keys` (false), `role_arn` (empty), `state_bucket`, `state_endpoint`, `env_allow` (extra variables the executor passes).
- **Environment allow-list** for the child process: the AWS credential variables, `AWS_REGION`, `AWS_DEFAULT_REGION`, `AWS_CA_BUNDLE`, `AWS_CONFIG_FILE` only if declared, and `TF_*` settings the executor itself sets. Nothing of vibey's.

### 7. Preflight and doctor

The adapter carries `PREFLIGHT_ARGV` (the `aws sts get-caller-identity` argv) and a `LOGIN_HINT` string, and `preflight() -> bool` runs the argv through the executor and, separately, confirms the returned account equals `[deploy.aws] account_id`. `vibey doctor` gains one line per check: `tofu` installed and its version, `aws` installed, identity resolves, account matches, state backend reachable. A failing line names what to fix and never prints a secret.

### 8. Relay posture and the state of record

8.b says a declared paid platform relays through the sovereign host. For an AWS deployment the sovereign host holds:

- **The ledger** (7.c): the rendered configuration's hash, the plan's digest, the consent digest, each verb's outcome and latency, resource ids, and redaction records.
- **The OpenTofu state**, in an S3 backend on the sovereign **Garage** (ADR-0043), not in AWS. OpenTofu's S3 backend takes a custom endpoint and path-style addressing; its native lock file (`use_lockfile`) avoids a separate lock table. **Both facts must be verified against Garage at implementation**: this record has not run them, and if Garage cannot honour the lock, the fallback is a lock held by the vibey ledger.

The relay's mechanics (how a request from the sovereign host reaches AWS and returns) are **handed to the relay spike**, which is not yet filed as an issue; this record does not decide them.

### 9. Defaults

Declared by #330's two maps, which do not exist yet: `DEPLOY_IAC_BY_TARGET["aws"] = ("opentofu",)` (the first is the default) and `DEPLOY_REGION_BY_TARGET["aws"] = "us-east-1"`. The region is a recommendation and a matter of price and latency, so it is an **operator ruling**; the key is overridable by `[deploy.aws] region`.

### 10. Test isolation and the live contract

- `aws` and `tofu` join `[tool.vibey.test_isolation] forbidden_executables` (#402), so no test can run either by accident.
- Unit tests run through a scripted executor against the table in decision 5; an in-memory fake serves the contract suite (the existing stub already does).
- The live test lives in `tests/live/` (a protected path: changing it needs a human merge), carries the `integration` and `paid` markers, and is gated on `VIBEY_AWS_LIVE`, the variable runbook 03 already names. It deploys the hello-world fixture image, polls to `Succeeded`, then deletes behind a consent. **Cost ceiling:** one Fargate task of the smallest size, no NAT gateway, torn down in a `finally`; the exact dollar ceiling is measured on the first run and written into the test, not guessed here. **Teardown proof:** `tofu state list` is empty and `aws resourcegroupstaggingapi get-resources --tag-filters Key=vibey:environment,Values=<env>` returns nothing.

### 11. Measurement

Once the measurement port exists (8.g), each AWS verb records its latency and outcome, with the exit class (`ok`, `refused`, `unknown`, `failed`). Until then each lane writes them to the ledger as ordinary events, so nothing is lost while the port is built.

## Security impact

An AWS account is a counterparty and is unverified until `sts get-caller-identity` matches the declared account (SD-01 §2). A mutation needs consent bound to the scope digest, which is provider-first, and is re-checked at the last boundary before any `apply` or `destroy`. A worker never blocks on a human: a refusal or a missing consent is a parked job with a gate, never a thread waiting. Credentials reach only the child process's environment, never the ledger, and stderr is redacted before it is recorded. Public IPs on tasks (decision 4) are the one deliberate widening; the security group admits only the load balancer.

## Migration

None for existing deployments: nothing deploys to AWS today. The in-memory stub stays as the contract double.

## Consequences

- It is new code with no family precedent (ADR-0095). The cost is bounded by keeping the adapter's shape identical to the Azure one.
- Two more binaries on every machine that deploys to AWS, both opt-in (8.h).
- Runbook 03 is stale in two ways: its first line says there is no `infrastructure/aws`, and it plans CloudFormation. This record amends the second; the runbook edit belongs to the docs wave.
- #1512 ("an AWS relay adapter passes the `CloudClientPort` contract suite and is declared-only") overlaps the existing stub. The stub is a contract double; whether #1512 closes on it or waits for the real adapter is the operator's call.

## Alternatives rejected

- **CloudFormation** (`aws cloudformation deploy`): AWS holds the state; rejected by ADR-0095.
- **The AWS CDK**: needs Node and compiles to CloudFormation; rejected by ADR-0095.
- **Direct signed HTTPS**: see decision 2.
- **The `aws` CLI alone**: it has no plan-and-apply model, so there is no consent-bound plan to apply.
- **Ambient credentials**: see decision 6.

## Verification owed at implementation

Arch Linux package names and versions for `opentofu` and the AWS CLI (10.f, dated); OpenTofu's S3 backend with a custom endpoint and `use_lockfile` against Garage; `tofu workspace select -or-create`; the exact JSON shape of `tofu plan -json` `resource_changes` against `NormalizedResourceChange`; ACM validation without a Route 53 zone; App Runner's availability if it is reconsidered; the first live run's real cost.

## Child lanes

Named by purpose and filed after this record is accepted, not before (none carries an issue number yet):

1. **The renderer:** renders a `DeploymentSpec` into OpenTofu configuration, a class beside its interface. Depends on this record.
2. **The CLI client:** `AwsCliCloudClient` implementing `CloudClientPort` and `CloudPlanPreviewPort`, with `PROVIDER = "aws"`, the preflight, the refusal order (provider mismatch, digest-bound consent, name and topology) before any subprocess, and the credentialed executor. Depends on the renderer, #493, #506 and #331's selector.
3. **The target maps and `[deploy.aws]`:** the two default maps and the config table with its keys. Depends on #330.
4. **The execute wiring:** `vibey worker` selecting the client by `[deploy].target` (today only `--azure` exists).
5. **Doctor lines and the installer entry** for `tofu` and `aws` (8.h, ADR-0019).
6. **The live contract:** the gated test, its cost ceiling and teardown proof. Touches a protected path.
7. **Isolation:** the two forbidden executables (#402).
