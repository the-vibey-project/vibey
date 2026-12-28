# Okta API Reference

Helps you call Okta's APIs correctly: what you can do, how to authenticate, and what is not covered. It also surveys the MCP servers (tool servers for AI assistants) for Okta.

**Use it when** you are automating Okta users, apps or governance from code.

```text
/plugin install okta-api-reference@vibey
```

## Before you rely on it

**This is a mid-2026 snapshot.** It was distilled from vendor documentation and public package and repository data. API surfaces, SDK versions and MCP tool lists change all the time.

Verify versions and tool lists against `developer.okta.com`, PyPI and the relevant GitHub repositories.

## Skills

- **okta-core-management-api**: the core Okta REST API (`/api/v1/...`) for workforce and customer identity.
  - Access: base URL and domain patterns, SSWS API tokens, OAuth 2.0 scoped tokens and Private Key JWT.
  - Use: the main resources (Users, Groups, Apps, Policies, Auth Servers, System Log and more), cursor pagination, rate-limit headers and System Log polling.
  - Python: the official `okta` PyPI package and its Pydantic-based v3.x design.
  - Gaps: it covers only the Management API, with no Authn flows and no Governance endpoints. Do not confuse it with the stale `okta-sdk-python` fork.
- **okta-iga-governance-api**: the separate Identity Governance (OIG) API (`/governance/api/v1` and `/v2`).
  - Access: OAuth only, with `okta.governance.*` scopes, gated by subscription and feature flags.
  - Resources: campaigns, access requests, entitlements, bundles, risk rules, security access reviews and more.
  - Python: there is no official SDK. Use raw HTTP with your own OAuth exchange, or the Okta Terraform Provider v6.1.0+.
- **okta-mcp-server-landscape**: the state of MCP servers for Okta automation.
  - Official: `okta/okta-mcp-server` (tools, auth, beta status), with no governance coverage.
  - Third party, core identity: Tako MCP, kapilduraphe, indranilokg and StackOne.
  - Third party, governance: one narrow, unreviewed, single-author project, `ashwinramn/okta-mcp-em-python`.
  - The signals that would change this picture.

## What it leaves out

The plugin does not cover the quirks and limits of Okta Workflows, the low-code automation product. See the `okta-workflows` plugin for that. It also covers no internal tooling built on these APIs.
