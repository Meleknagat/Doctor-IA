# MCP research and integration decision

**Reviewed:** 2026-12-08  
**Scope:** Whether MEDVERSE needs a Model Context Protocol (MCP) integration now. This is an implementation fit assessment, not a security certification.

## What MCP provides

MCP is an open protocol for connecting an AI application to external tools, data sources, and workflows. It does not provide a language model or inference endpoint by itself. A product needs an MCP client/host and one or more MCP servers, with explicit authorization and tool exposure.

VS Code supports local command/stdio servers and remote HTTP servers. Its official guidance warns that local servers can execute code and access services using the user's permissions. Workspace-shared MCP configuration should therefore be treated like executable configuration, and credentials must not be put in chat or committed configuration.

## Fit for this repository

The current MEDVERSE user-facing assistant calls backend model adapters (including the OpenAI-compatible adapter used for Groq) and has no MCP client or product workflow that requires external tools. MCP would not make Groq voice communication real-time and would not add MedGemma inference. Installing a server would add permissions, credentials, operational dependencies, and a new trust boundary without enabling a required user feature.

**Decision: do not install or configure an MCP server for the MEDVERSE application at this stage.** Keep the existing backend AI-provider path. Revisit MCP only for a defined, consented workflow that needs a specific external tool, with a named owner and data-flow review.

If a future clinician-facing agent needs tools, expose only purpose-built backend operations. Each operation must independently enforce role, tenant, consent, and record scope; MCP tool availability is not authorization. Start read-only, require explicit confirmation for writes, log actions without health payloads, and never permit model-generated SQL or code to execute against clinical systems without strict validation and isolation.

## Security and cost considerations

- Treat each server as executable or delegated authority. Review its publisher, source, requested scopes, endpoint, transport, and update process before enabling it.
- Prefer short-lived OAuth or narrowly scoped credentials from a secret store. Do not commit PATs, place credentials in shared `.mcp.json`, or reuse broad personal tokens.
- Limit the enabled toolsets; default to read-only when supported. Require user confirmation for consequential writes and inspect the server's tool output.
- An MCP server may be free/open source while its host, model plan, downstream API, cloud runtime, or self-hosting is paid. Confirm current plan terms and service pricing for any selected deployment; none was required or configured here.
- MCP server output is untrusted input. Apply the same prompt-injection, output validation, audit, retention, privacy, and consent controls as other external data.

## Sources

- [MCP introduction](https://modelcontextprotocol.io/introduction) — definition and protocol purpose.
- [MCP security best practices](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices.md) — authorization threats and mitigations.
- [VS Code: Add and use MCP servers](https://code.visualstudio.com/docs/agent-customization/mcp-servers) — local/remote setup, configuration, and server trust warnings.
- [Official GitHub MCP Server](https://github.com/github/github-mcp-server) — example server assessed separately in [GITHUB_REPOSITORY_RESEARCH.md](GITHUB_REPOSITORY_RESEARCH.md).

## Repository status

No MCP runtime dependency, server configuration, token, or external tool permission was added as a result of this research.
