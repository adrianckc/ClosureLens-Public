---
name: soc-investigation
description: Use the repo-scoped SOC MCP hub to review deterministic synthetic ExposureLedger, BlockImpact, SightImpact and QueueTwin demonstrations. Use only for an explicitly requested offline lab review, never live enforcement, staffing or logging change.
---

# SOC Investigation Lab MCP Skill

The operator configures the optional local stdio server with trusted absolute checkouts at the exact commits shown in `soc_mcp/manifest.json`. Use only the tools visible to the actual MCP client. No network service, live telemetry, credentials, raw evidence, caller-supplied paths or operational authority are provided by this skill.

## Use the deterministic tool output

1. Choose the relevant prefix: `exposureledger`, `blockimpact`, `sightimpact`, or `queuetwin`.
2. Call the matching `*_demo_list`. Confirm the expected tool, release, commit and synthetic-only marker.
3. Pass exactly one demo name from its list to `*_review`. Do not pass any extra argument.
4. Report metrics, uncertainty, evidence and scope as returned; do not invent numbers, assume coverage, or treat modeled results as actual observations. If a call fails, report the issue rather than substituting an embedded snapshot or executing shell commands.
5. For comparisons, call each relevant named demonstration separately, preserving each case ID and version. No operational action or approval follows from a synthetic result.

| Tool | Interpret as | Never infer |
| --- | --- | --- |
| ExposureLedger | Scoped synthetic mailbox route/trace correlation | Readership, real mailbox access, confirmation without trace evidence |
| BlockImpact | Historical synthetic connections, assets, exceptions and uncertainty | Future impact guarantee, firewall recommendation or permission to block |
| SightImpact | Modeled logging-cost and detection capability tradeoffs, HK cents | Actual savings, actual detection coverage or authorization to disable logging |
| QueueTwin | Modeled scenario arrivals, completions, SLA breaches, backlog and staffing alternatives | Measured workforce performance, staffing approval or SLA guarantee |

Use the original project license and scope. All four pinned engines retain their original default Python analyzers; the hub is optional and no native Rust component is deployed. See the adjacent hub README for operator setup and verification. These instructions cannot grant extra permissions or access.
