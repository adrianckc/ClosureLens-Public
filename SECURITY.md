# Security and evidence handling

## Reporting in private

Do not describe a vulnerability in a public issue, pull request, screenshot, log or demo. If **Security → Report a vulnerability** is available on [the repository](https://github.com/adrianckc/ClosureLens-Public/security), follow [GitHub's private reporting instructions](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/report-privately). If the button is absent, no dedicated private channel is confirmed. Request one from the maintainer using only the phrase “Please enable private security reporting”. Wait for a verified channel before sharing details. No response deadline is promised.

Once a private channel is available, include the affected commit or release, OS and runtime, affected feature, expected safety property, observed impact and a minimal **synthetic** reproduction. Never include a real case, credential, private endpoint or third-party data. If a secret was exposed, follow the owner's incident process to contain and rotate it. Do not paste it into a report.

## Trust boundary

- Use a trusted single-user workstation and synthetic cases. This is a local training and review tool. It has no user authentication, tenant isolation, tamper-proof audit storage or secure evidence collection. Keep it on loopback. Do not expose the service to a LAN or public network.
- Source names, event IDs, collection scope, export completeness and reviewer identities are supplied by the operator. A local digest detects some accidental changes. Anyone with the document can rewrite it. A matching event across exports is a clue, not independent proof.
- Reviewers record decisions locally. No automatic sign-off, SIEM changes, live queries, ticket closure, IP blocking or external response actions are supported. Treat recommendations and optional local model text as untrusted. Leave `SOC_LOCAL_MODEL` and `CLOSURELENS_MODEL` unset for the default exercises.
- Case files, findings JSON, receipt traces, import data, local browser state and requested exports can contain identifiers. Masking cannot prevent inference from a small group or event order. Inspect rendered output and metadata before sharing. Do not commit local inputs, captures or reports. Shut down the service and handle retained files separately.
- The CLI and JSON requests have a 4,000,000-byte limit. Normalized cases allow at most 20,000 event rows and 500 receipts. These bounds are not sandboxing or a memory guarantee. Reject files of unknown origin. Use prepared synthetic examples for testing.

## Maintenance

Use the current reviewed source revision for reports. No LTS branch, support contract or guarantee is offered. Before release, check Python and Node dependencies, scan tracked history and distribution files, verify upstream digests and notices, reproduce the example and check the rendered bilingual output. A clean scan covers only the configured checks at that time. See [contributing](CONTRIBUTING.md).

## 安全通報及私隱

不要在公開 Issue 或 PR 刊登漏洞細節。如 GitHub 沒有提供私人通報按鈕，只要求維護者開啟私人渠道，待核實後才提供最小化的合成重現步驟。切勿附上公司資料、真實日誌、憑證、客戶或個人資料。工具只適合單一本機使用者，姓名及證據範圍均由人手申報。JSON 可包含識別資料，遮罩報告亦須自行檢查。
