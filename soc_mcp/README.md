# Optional SOC Investigation Lab MCP hub

This separate, read-only stdio adapter runs the standalone pinned ExposureLedger, BlockImpact, SightImpact and QueueTwin engines (not the older ClosureLens embedded snapshot). Each engine exposes a separate synthetic demo list and exact review. BlockImpact reviews past connection counts, affected assets, applications, exceptions and uncertain scope; it does not change firewall rules. SightImpact reports synthetic modeled capability and HK-cent cost tradeoffs; no actual savings, live coverage guarantee, or logging change. QueueTwin replays modeled queue capacity and SLA tradeoffs; no actual staffing approval or guarantee. It does not read caller files, contact a mailbox, approve operational action, or accept URLs, credentials, shell commands or raw data. No runtime fetch, clone, build or model call. Existing ClosureLens UI/CLI, dependencies and Docker images are unchanged.

## Setup (trusted operator only)

Use Python 3.12+ and Git. Install the optional requirements in a separate virtual environment. Clone the public [ExposureLedger](https://github.com/adrianckc/ExposureLedger-Public) separately, checkout the precise commit in manifest.json (v1.0.1), and keep it clean. Do the same for [BlockImpact](https://github.com/adrianckc/BlockImpact-Public), pinned to v1.0.0 source commit in manifest.json. Clone [SightImpact](https://github.com/adrianckc/SightImpact-Public) at the pinned v1.1.0 commit. The default Python analyzer is used; no optional Rust library or indexed native optimizer is copied or built. Clone [QueueTwin](https://github.com/adrianckc/QueueTwin-Public) at the pinned v1.1.0 commit. Only the original default Python scheduler is used; no optional optimized scheduler or Rust library is copied or built. Source and demos are checked against pinned SHA-256 hashes; use normal LF checkout. The engine imports only verified source bytes in a private temporary snapshot, runs in a separate isolated Python interpreter, and expires each fixed execution after 15 seconds; input 64 KiB and stdout 2 MiB. No sandbox claim: the trusted engine and installed packages are Python code and must be reviewed by the operator. No inherited credentials or dotenv configurations are used by the hub/worker. Only stdio is enabled; do not expose as a network service.

For example, configure an MCP client with the executable being the absolute Python interpreter of the hub virtual environment and arguments:

    -I
    -B
    /absolute/path/ClosureLens-Public/soc_mcp/server.py
    --exposureledger
    /absolute/path/ExposureLedger-Public
    --blockimpact
    /absolute/path/BlockImpact-Public
    --sightimpact
    /absolute/path/SightImpact-Public
    --queuetwin
    /absolute/path/QueueTwin-Public

The checkout must be a regular, absolute standalone Git clone (not redirected by symlink/junction); the pinned HEAD and exact selected file hashes are checked before tools become available. The operator controls paths, not the MCP client. Use the demo list then pass one exact demo name to the review tool. The review returns the complete deterministic standalone report. ExposureLedger includes route evidence, unmatched traces and uncertain conditions. BlockImpact includes historical impact and exception evidence, not a future impact guarantee. A matching rule alone does not prove delivery; delivery does not prove readership. Use for human-reviewed synthetic lab work only.

Run the actual SDK stdio and parity regression by setting SOC_MCP_EXPOSURE_CHECKOUT, SOC_MCP_BLOCKIMPACT_CHECKOUT, SOC_MCP_SIGHTIMPACT_CHECKOUT and SOC_MCP_QUEUETWIN_CHECKOUT to the respective trusted absolute checkouts and executing the separate environment's Python from this directory:

    python -m unittest -v test_stdio

The optional SDK runtime requirements are fully version-pinned and checked in an isolated environment (pip check and separate pip-audit). The dedicated CI audits both supported platforms; this does not imply absence of unknown vulnerabilities. The repo-scoped [SOC MCP Skill](../.agents/skills/soc-investigation/SKILL.md) documents safe deterministic tool use; it does not grant permissions.

The original project licenses, scope and required notices apply. This adapter remains under this repository's existing PolyForm Noncommercial 1.0.0 terms; no standalone engine is redistributed here.
