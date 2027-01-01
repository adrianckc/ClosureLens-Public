# Optional SOC Event Gateway — five-engine synthetic edition

This separate, local-only synthetic gateway accepts signed events for the pinned [ClosureLens Review Engine v2.2.0](https://github.com/adrianckc/ClosureLens-Review-Engine/releases/tag/v2.2.0), exact commit `d5282401150fc7834d31aafa11bf2f05d6440e96`, [MissedSignal v1.0.2](https://github.com/adrianckc/MissedSignal-Public/releases/tag/v1.0.2), exact commit `d00dd287a1e1335d810277ba10b77223bd7fee88`, [ShiftTrace v1.0.0](https://github.com/adrianckc/ShiftTrace-Public/releases/tag/v1.0.0), exact commit `56f74aabc3656a439f9ce2131da3cb1c30996812`, [ExposureLedger v1.0.1](https://github.com/adrianckc/ExposureLedger-Public/releases/tag/v1.0.1), exact commit `8978ecf6ef18bc262286d5f37b55d94550b33f15`, and [DFIR Lab Rust v0.3.1](https://github.com/adrianckc/DFIR-Lab-Rust/releases/tag/v0.3.1) at the [MCP capability release commit](https://github.com/adrianckc/DFIR-Lab-Rust/commit/58d093977bf1245c43c96c6f7450fafc8fbc96cf) `58d093977bf1245c43c96c6f7450fafc8fbc96cf`. It exposes no live queries, real incident inputs, notification, ticket update, operational approval or outgoing webhook. It does not modify the existing ClosureLens app, CLI, MCP, Docker configuration or their dependencies. The standalone Review Engine's and DFIR Lab Rust's Apache-2.0 terms and notices and MissedSignal's, ShiftTrace's and ExposureLedger's PolyForm Noncommercial 1.0.0 terms and notices remain separate; only their verified local engines are executed. The gateway is governed by this repository's existing PolyForm Noncommercial 1.0.0 license.

## Operator setup

Use a trusted Python 3.12+ environment and Git. Set up a separate virtual environment and install only the pinned optional dependencies with `python -m pip install --no-deps -r soc_events/requirements.txt` followed by `python -m pip check` (using that environment's interpreter). Separately clone the standalone Review Engine, MissedSignal, ShiftTrace, ExposureLedger and DFIR Lab Rust and checkout their exact commits above, as regular, non-redirected absolute local Git directories. The operator may download public source during setup; runtime never clones, builds, fetches or imports arbitrary checkout files. Runtime verifies HEAD and SHA-256 of the exact required sources and bundled six ClosureLens, 17 MissedSignal, four ShiftTrace, four ExposureLedger and three DFIR synthetic cases against [manifest.json](manifest.json); a separate temporary private snapshot per Python engine of just those modules is used by an isolated Python subprocess. MissedSignal uses its existing indexed/direct Python replay, not Rust, the web app or the MCP adapter. ShiftTrace uses its original deterministic handover analysis, without UI, imports, Skill execution or notifications. ExposureLedger uses its original indexed Python rule/coverage engine, without mailbox or SIEM access. No engine source is redistributed in this repo.

DFIR uses the original native CLI, not its MCP or Ollama reviewer. The pinned capability commit includes the three independently tested fixed v3 journal/auth/audit fixtures. In that trusted checkout, verify it is clean and at the exact commit, then build the CLI during operator setup only:

    cargo build --locked --release --bin dfir-lab

Record the SHA-256 of the trusted resulting executable: Windows `(Get-FileHash -Algorithm SHA256 -LiteralPath target/release/dfir-lab.exe).Hash.ToLowerInvariant()`; Linux `sha256sum target/release/dfir-lab` (use just the lowercase digest). Keep source, binary and recorded hash under the operator's control. Runtime requires this hash via `--dfir-sha256`, checks the pinned Cargo files and tracked Rust source hashes and verifies the binary's bytes and version before running a private copied executable. This is an integrity pin, not a signature or proof that the binary was compiled from these sources; trust in the local build, toolchain, OS and operator remains necessary. The gateway does not build or download anything at runtime.

Pre-create a dedicated private local state directory and a separate private file containing exactly 32 cryptographically random raw bytes (not a hex string). Keep both outside Git. The gateway checks the opened object rather than just its pathname: Linux requires current-user ownership and owner-only permissions (0700/0600), and Windows requires a current-user-owned state directory and a discretionary ACL with no untrusted grants. Private files may be owned by the current user, local SYSTEM, or local Administrators (including files created by an elevated process); all three are already trusted on Windows. The DACL is still checked on the opened file. The private directory also requires inheritable owner Full Control to ensure subsequently created files and subdirectories receive an appropriate private ACL. Null or unsupported ACLs, redirects, and hardlinked private files are rejected. Windows also rejects device/stream aliases and remote drives. Ancestors must not allow untrusted parties to delete/rename the selected path or modify its protection; ordinary read/traverse or unrelated sibling creation is permitted. On Linux a trusted sticky temporary parent is permitted. A user-profile folder with other accounts granted Modify may therefore be unsuitable even if the final secret is private. Choose an operator-controlled existing parent; do not change broad system/profile ACLs to make the check pass.

From `soc_events` in the trusted checkout, the following Python setup illustrates creating new protected directories and key without writing secret bytes until access is restricted. Replace the example absolute parent with a suitable existing local directory; if already using private files, keep them and verify their permissions instead.

```python
import os, secrets
from pathlib import Path
from file_security import private_mkdir

private = Path("/absolute/trusted-parent/gateway-private")
private_mkdir(private)
private_mkdir(private / "state")
flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
with os.fdopen(os.open(private / "gateway-secret.bin", flags, 0o600), "wb") as stream:
    stream.write(secrets.token_bytes(32))
```

Use a local drive path on Windows (for example `C:/trusted-parent/gateway-private` if the parent exists and meets the checks). Creation fails instead of changing an existing ACL or replacing a key. Never print or share the secret, and do not reuse an actual API token, password, signing key, or production webhook secret. Existing state databases or sidecars with unsafe permissions are rejected; back them up and have the operator review owner-only permissions rather than resetting active replay history. The gateway restricts permissions for new SQLite files on Linux and creates worker snapshots below the private state directory. Windows state files inherit the directory's private ACL. This is defense-in-depth for a trusted single-user workstation, not an OS sandbox or proof against a malicious administrator, same-user process, or filesystem outside the documented local trust boundary.

From the ClosureLens checkout invoke the optional environment's Python with this argument sequence (replace the absolute paths with trusted local operator-owned paths):

```text
-I -B /absolute/ClosureLens-Public/soc_events/gateway.py
--closurelens /absolute/ClosureLens-Review-Engine
--missedsignal /absolute/MissedSignal-Public
--shifttrace /absolute/ShiftTrace-Public
--exposureledger /absolute/ExposureLedger-Public
--dfir /absolute/DFIR-Lab-Rust
--dfir-sha256 <recorded-lowercase-cli-sha256>
--state-dir /absolute/private/state
--secret-file /absolute/private/gateway-secret.bin
--port 8780
```

No external network socket is opened. The server binds IPv4 `127.0.0.1` only and requires exact Host `127.0.0.1:8780` (or the chosen port). No browser or reverse-proxy use: Origin, forwarding, transfer encoding, content encoding and Expect headers are rejected. Do not expose or tunnel the port, enable CORS, or forward live SIEM traffic. Use a direct local trusted test client; HTTP has no TLS and assumes a trusted local machine. The private files are not an OS sandbox; an administrator or another process with access to them is outside the trust boundary.

## Signed protocol

POST `/events` with `Content-Type: application/json`, an exact Content-Length (1–4096 bytes) and precisely:

```json
{"version":1,"event":"closurelens.review","fixture":"late-evidence"}
```

Allowed fixture IDs for `closurelens.review`: late-evidence, partial-coverage, missing-citation, brute-force, phishing, clean-control.

For `missedsignal.replay` the same version-1 JSON envelope is used with one of these 17 existing synthetic IDs: late-arrival, qradar-visibility, missing-field, run-failure, suppression, no-ticket, control, sentinel-replay, elastic-replay, custom-gateway-replay, qradar-export, sentinel-export, splunk-export, opensearch-partial, shared-dependency, counterevidence, duplicate-risk. For `shifttrace.handover`, the four fixed synthetic fixture IDs are lost-context, ownership-gap, verified-close and review-intake (the original Handover Skill cases, before any import). For `exposureledger.review`, the four fixed synthetic fixture IDs are finance-mailbox, conflicting-traces, internal-actions and partial-history (the original public example files). For `dfir.review`, the fixed fixture IDs are journal, auth and audit. Auth uses fixed year 2025, UTC offset +08:00 and boot lab-boot; audit uses boot lab-boot. The native CLI analyzes a fixed fixture into a private temporary case, then checks the exact deterministic replay and receipt with `verify-v3`. There are no caller-supplied paths, formats, binaries, CLI options or receipt fields. A fixture belonging to a different event is invalid. No other event or property is permitted. Example: `{"version":1,"event":"missedsignal.replay","fixture":"late-arrival"}`. No raw case, file path, URL, command, cookie or token field.

Each POST and GET requires three headers:

- `X-SOC-Timestamp`: current Unix epoch seconds as canonical decimal ASCII, within ±300 seconds of gateway host time.
- `X-SOC-Delivery-ID`: 32 lowercase hexadecimal characters, generated from 16 random bytes, unique per intended delivery.
- `X-SOC-Signature`: `sha256=` followed by lowercase HMAC-SHA256 hex. The HMAC key is the 32 raw bytes above. The signed message is ASCII method, newline, exact path, newline, timestamp, newline, delivery ID, newline, followed immediately by the exact body bytes. GET body is empty. Sign the actual sent bytes, not a parsed/re-serialized object.

POST returns 202 with a delivery ID, current state and duplicate flag. A valid identical replay (same ID and exact raw bytes) returns the same delivery state without scheduling additional work; reuse of an ID with a changed body returns 409. An expired or wrong signature returns 401 even for an existing ID. For an authentic duplicate after the timestamp window use a fresh timestamp/signature with the original body and ID. No duplicate is inferred from similarity of fixtures. A signed `GET /events/<delivery-id>` must include that same ID in the signed headers; returns 202 for pending/running, 200 for completed or failed, 404 for unknown. A completed response contains the full synthetic deterministic engine result, pinned revision and attempts, not a real approval. MissedSignal preserves recorded runs/alerts/tickets separately from trial/model results; a replay prediction cannot establish actual alert delivery or missing logs and cannot deploy a rule. ShiftTrace preserves the supplied fixed as_of cutoff, original owner/deadline/evidence, overlapping open/omitted/overdue work and rejected resolutions. A recorded closed state is not proof of supported closure; a false hold alone is not a closure verdict. Even a structurally supported synthetic decision leaves the draft unacknowledged. It cannot acknowledge, close, update or notify on an actual ticket. ExposureLedger preserves the exact revision windows, route outcomes, trace IDs, coverage and history gaps. Confirmed is scoped delivery evidence, not readership or proof of who accessed a message; rule matches alone are not confirmation. Potential, blocked, unknown, local and outside outcomes must remain distinct. No actual email contents, addresses, accounts or trace queries are accepted or fetched. DFIR returns the complete structured synthetic report, artifact manifest and verified ephemeral unsigned receipt digest. The manifest creation timestamp and its resulting receipt digest vary per computation; replay of a delivery ID retains the original stored result. Standalone parity compares the full report and manifest except the creation timestamp, and independently verifies each receipt. Masked synthetic labels, candidate rules and evidence IDs are teaching clues, not proof of compromise, causal relationship, command completion, safety, provenance or chain of custody. No raw log lines, actual evidence, local model calls or operational actions. A failed response has a null result; no exception or secret is returned. All success responses explicitly set synthetic-only and no-operational-approval markers.

Minimal local test client example (never print the secret):

```python
from pathlib import Path
import hashlib, hmac, http.client, json, secrets, time
secret = Path("/absolute/private/gateway-secret.bin").read_bytes()
ident = secrets.token_hex(16)
body = json.dumps({"version":1,"event":"closurelens.review","fixture":"late-evidence"}, separators=(",", ":")).encode()
def request(method, path, body=b""):
    stamp = str(int(time.time()))
    prefix = f"{method}\n{path}\n{stamp}\n{ident}\n".encode("ascii")
    sig = "sha256=" + hmac.new(secret, prefix+body, hashlib.sha256).hexdigest()
    headers = {"Host":"127.0.0.1:8780", "X-SOC-Timestamp":stamp, "X-SOC-Delivery-ID":ident, "X-SOC-Signature":sig}
    if method == "POST":
        headers.update({"Content-Type":"application/json","Content-Length":str(len(body))})
    conn = http.client.HTTPConnection("127.0.0.1",8780,timeout=8)
    try:
        conn.request(method,path,body=body if method=="POST" else None,headers=headers)
        resp=conn.getresponse()
        return resp.status,json.loads(resp.read())
    finally:
        conn.close()
print(request("POST","/events",body))
for _ in range(160):
    time.sleep(.25)
    code,result=request("GET","/events/"+ident)
    if code != 202:
        print(code,result)
        break
```

## Durable queue and limits

The private SQLite database atomically reserves delivery IDs using a unique primary key and FULL synchronous commits. A process-exclusive OS state lock prevents concurrent gateways from recovering the same queue. Accepted IDs and SHA-256 body digests are retained, not silently expired; the raw body, credential, signature, headers and error strings are not stored. A metadata-only audit records delivery ID, timestamp, transition and attempt number. Synthetic results are retained; rejected unauthenticated requests are not persisted or logged (also limits disk amplification). Normal access logs are disabled.

Defaults: up to 32 pending/running jobs, 1024 total retained delivery IDs, one worker, eight in-flight HTTP threads, backlog eight; queue or lifetime cap returns 503 (Retry-After 2); saturated connection slots immediately close excess sockets. A five-second request connection deadline covers slow header/body reads. Each deterministic isolated worker invocation is limited to 15 seconds, 64 KiB fixed fixture input and 256 KiB maximum output for ClosureLens, a separate 32 KiB cap for MissedSignal (largest fixed fixture report approximately 24 KiB), 8 KiB for ShiftTrace (largest fixed report approximately 3.3 KiB), 8 KiB for ExposureLedger (largest fixed report approximately 4.3 KiB), and 8 KiB for DFIR, plus a 4 KiB status envelope. DFIR separately limits input to 8 KiB, each generated artifact read to 8 KiB, CLI stdout to 1 KiB, manifest to 4 KiB, receipt to 65 bytes and trusted CLI executable to 16 MiB; the analyze and verify-v3 commands share a 15-second budget. Native CLI generation also enforces its upstream artifact limits. Temporary cases are removed on normal success/failure, but abrupt process/OS failure may leave synthetic artifacts. Worker failure retries once, then terminal failed. Restart reclaims interrupted running jobs only within the two-attempt limit; completed IDs remain idempotent. If durable state cannot be updated, the worker stops and leaves the running row recoverable; operator restart is then required. No automatic replay of terminal failures. The engine is read-only, so crash recovery can repeat a deterministic computation but never an external action.

Retention deliberately fails closed at the total limit instead of deleting IDs and weakening replay protection. Stop the server before separately archiving or retiring the state directory under an explicit retention decision; never reset an active store just to clear capacity. A new state directory is a new replay history, not a continuation. Stop with Ctrl+C; process death may leave a private temporary snapshot or running row, and OS release of the state lock enables safe restart. No claim of production-scale availability, authentication of external actors, validation of real evidence, or immunity from local malicious administrators.

## Verification

Set SOC_EVENTS_CLOSURELENS_CHECKOUT, SOC_EVENTS_MISSEDSIGNAL_CHECKOUT, SOC_EVENTS_SHIFTTRACE_CHECKOUT, SOC_EVENTS_EXPOSURELEDGER_CHECKOUT and SOC_EVENTS_DFIR_CHECKOUT to the respective trusted absolute standalone checkouts; set SOC_EVENTS_DFIR_SHA256 to the recorded executable digest and run `python -m unittest -v test_file_security test_gateway` from `soc_events` in the separate environment. If the default temporary directory has unsafe ancestry, set SOC_EVENTS_TEST_ROOT to an existing local test parent with trusted ancestry (never weaken existing ACLs). The optional workflow runs real TCP loopback HTTP, strict request/authentication handling, queue bounds, concurrent idempotence, process restart, worker recovery/failure/timeout and full deterministic parity for all 34 bundled public synthetic cases on Windows/Linux. The same workflow builds the pinned Rust CLI with Cargo locked dependencies before runtime tests; the original DFIR project owns its Rust build/dependency policy. Cargo lockfile pinning is not a vulnerability scan; this workflow does not add a Cargo advisory audit. A separate dependency-audit job checks the six exact optional runtime pins. Original dashboard/MCP workflows are unmodified.
