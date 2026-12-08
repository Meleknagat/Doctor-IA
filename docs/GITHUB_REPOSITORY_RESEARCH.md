# GitHub repository and MedGemma research

**Reviewed:** 2026-12-08  
**Scope:** Official repositories relevant to developer tooling and the requested MedGemma direction. This is not a dependency approval or clinical validation.

## Official GitHub MCP Server

| Item | Finding |
|---|---|
| Repository | [github/github-mcp-server](https://github.com/github/github-mcp-server), identified by GitHub as its official MCP server |
| Purpose | Gives an MCP host GitHub read/write operations across repositories, issues, pull requests, code, and Actions |
| Hosting | GitHub documents a hosted endpoint (`https://api.githubcopilot.com/mcp/`) and a local Docker-based server |
| Authentication | Remote OAuth or PAT depending on host; local setup supports OAuth and PAT. PAT permissions determine the server's effective access |
| License / maintenance | Repository source is MIT-licensed and includes a security-reporting policy. The upstream README lists ongoing commits; verify current releases, advisories, and policies again before adoption |
| Cost | The repository license does not establish that the GitHub host, Copilot plan, API use, or self-hosting is free. Confirm plan/API limits and compute costs for the actual deployment |
| MEDVERSE decision | Not a product dependency. Optional for developer-only repository workflows; do not attach it to the healthcare assistant or give it clinical data |

If enabled for development, configure only the necessary read-only toolsets first, use a dedicated least-privilege credential, and keep write/Actions tools disabled unless there is a specific reviewed task. OAuth/PAT access can expose or mutate every resource allowed to that credential. Never put tokens in tracked configuration or the client bundle. Tool permissions do not replace user review or repository branch protections.

## Google Health AI Developer Foundations / MedGemma

The [official MedGemma developer overview](https://developers.google.com/health-ai-developer-foundations/medgemma) and current [model card](https://developers.google.com/health-ai-developer-foundations/medgemma/model-card.md.txt) describe MedGemma 2 variants:

- **E4B**: multimodal text, image, and audio input; text output. Official getting-started estimates are about 18 GB inference memory and 24 GB+ recommended hardware at 16-bit. A mixed-precision 4-bit LiteRT-LM build is estimated around 4–5 GB inference memory and 12 GB+ recommended hardware.
- **26B MoE (A4B active)**: text and vision input; text output. Official estimates are about 58 GB inference memory and 80 GB+ recommended hardware at 16-bit.
- Google describes tool calling, grounding with supplied sources, and medical tasks as capabilities for developer applications. Generated SQL, FHIR queries, Python, answers, and citations still require application-side authorization, validation, sandboxing, and task-specific evaluation.
- The model is not clinical-grade; Google requires developers to adapt and validate for their use case. Do not present benchmark results as evidence of clinical safety or accuracy in this application.

The official [Google-Health/medgemma repository](https://github.com/google-health/medgemma) contains sample code, notebooks, and cookbook material. Its repository code is Apache-2.0 licensed, but that does **not** license the model weights: HAI-DEF model terms apply separately. The repository README currently describes an earlier MedGemma generation, so use the current Google model card/getting-started guide and the exact selected model page rather than relying on its README for current modalities or versions.

The [HAI-DEF Terms of Use](https://developers.google.com/health-ai-developer-foundations/terms.md.txt) and [Prohibited Use Policy](https://developers.google.com/health-ai-developer-foundations/prohibited-use-policy.md.txt) govern use of the weights and derivatives, including distribution and hosted-service conditions. Review the current terms and prohibited uses with the responsible legal/compliance owner before downloading, fine-tuning, redistributing, or hosting a model. Google Cloud Model Garden online inference is priced separately; on-premises and local deployment still incur hardware and operations costs.

### MEDVERSE decision

No MedGemma package, model weights, cloud endpoint, or hardware requirement was added. The repository has an existing backend provider abstraction, but MedGemma is not configured. Before implementation, select the exact model and runtime, confirm the applicable terms and hosting costs, measure supported hardware, define consent/privacy controls, and build evaluation for the intended languages and synthetic test cases. Keep deterministic emergency handling independent of the model; do not automate diagnosis, prescribing, or dispensing.

## Sources

- [GitHub MCP Server README](https://github.com/github/github-mcp-server) and [remote server documentation](https://github.com/github/github-mcp-server/blob/main/docs/remote-server.md)
- [GitHub MCP Server license](https://github.com/github/github-mcp-server/blob/main/LICENSE) and [security policy](https://github.com/github/github-mcp-server/blob/main/SECURITY.md)
- [MedGemma overview](https://developers.google.com/health-ai-developer-foundations/medgemma)
- [MedGemma 2 model card](https://developers.google.com/health-ai-developer-foundations/medgemma/model-card.md.txt)
- [MedGemma deployment and hardware estimates](https://developers.google.com/health-ai-developer-foundations/medgemma/get-started.md.txt)
- [Google-Health/medgemma source repository](https://github.com/google-health/medgemma) and [source-code license](https://github.com/google-health/medgemma/blob/main/LICENSE)
- [HAI-DEF Terms of Use](https://developers.google.com/health-ai-developer-foundations/terms.md.txt) and [Prohibited Use Policy](https://developers.google.com/health-ai-developer-foundations/prohibited-use-policy.md.txt)
