# Review UI candidate

Base of the original UI candidate: 83e9105a8747699c0d1dccfc7cf11b8e33817720. The candidate evidence below was captured before the 2.2.0 release-label update. The prior exact report comparison excludes subsequent version-label changes.

The Review view now shows the existing failed-check count, deferred receipt count and decision state before the claims table. The score is explicitly not an approval. A keyboard-focusable jump goes to closure checks; receipt search filters only the displayed list and clear restores the input focus. No engine, policy, data model, report or approval gate changes.

The original LAB-008 workflow JSON was byte-identical before and after (SHA-256 635d07c5992359a30c3fb67ebdd4edf5f8088a00fd1198285eebb9327d773920). Windows local verification: 146 regression tests, original complete browser suite, bilingual reports, 1440/768/390 px review and search checks. The first narrow-screen capture exposed a broken decision label; corrected the layout and retested. New persistent interaction assertions are in workflow_smoke.py. No approved baseline replaced.

Reference-only interaction patterns: Open UI [Linear](https://github.com/21ar/open-ui/blob/0893fb620189901d166da397217be5c59f8223b1/guides/references/1379141033/DESIGN.md) and [Superlist](https://github.com/21ar/open-ui/blob/0893fb620189901d166da397217be5c59f8223b1/guides/references/1374177408/DESIGN.md) informed focus and state anchoring. Original application design tokens, no external media/code. Synthetic only, no production claims.

Run the existing locked build and browser checks before promotion. The local checks are evidence, not a substitute for branch CI.

## 2.2.0 release preparation

On 2026-12-29, the release-labeled build was revalidated locally on Windows. The complete synthetic LAB-008 workflow JSON remained byte-identical (SHA-256 `635d07c5992359a30c3fb67ebdd4edf5f8088a00fd1198285eebb9327d773920`). 146 regression tests, seven offline engines, full existing browser/PDF workflow and the portable interview check passed. The eight refreshed HTML/PDF pairs were generated from synthetic material; all eight PDFs identify 2.2.0 and retained the prior page counts. [Actual new Review screen](review-overview.png). Candidate branch CI passed [5/5](https://github.com/adrianckc/ClosureLens-Public/actions/runs/52508604897); the release branch must pass its own CI before promotion.
