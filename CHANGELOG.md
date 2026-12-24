# Changelog

## 2.1.0rc1 · Release candidate 1 (v2.1.0-rc.1)

### Evidence review

- Separate recorded events, cited judgments and missing evidence. A chronological trace links each distinct event to all available receipts. Inspect missing source intervals separately from incomplete citations.
- Hold a new approval when a known in-scope receipt or confirmed gap falls beyond the cutoff. Historical counts stay unchanged. A reviewer can still return or escalate the case. The UI, team view, combined workflow and bilingual reports identify pending evidence.
- Reject failed or unavailable citations, empty exports with the wrong declared columns, non-finite nested JSON numbers, malformed identifiers and repeated or invisible gap references. Compare reviewer names after Unicode and whitespace normalization.

### Installation and maintenance

- Extract a local Python wheel for normalized JSON review. Keep the original application entry points and the PolyForm Noncommercial 1.0.0 terms. No package registry release is implied.
- Update FastAPI to 0.135.4 and pin Starlette 1.11.2. Recreate the environment when upgrading. The resolved Starlette 0.52.1 used in the reference v2.0 install has published advisories.
- Add Windows and Linux wheel checks, dependency and secret scanning steps, synthetic replay fixtures, a local benchmark, issue forms and reporting guidance.

### Compatibility and upgrade

Existing normalized inputs, API routes, stage protocols, six example outcomes, optional AI defaults and the graph remain in place. New result fields include `trace`, `review.holds` and team `held`. Update strict consumers. Raw JSON is unmasked. Keep an untouched copy of earlier cases. Previously accepted invalid records or an old approval that ignores pending evidence can now fail validation. Review the original evidence independently. Preserve history and prepare a corrected copy for a new review. Never edit historical hashes to force approval.

## 2.0.0 · Public source baseline

[Source snapshot](https://github.com/adrianckc/ClosureLens-Public/commit/4bb57b16e32a25016cb7fb62d0a2ca93c616eb53) includes the interactive investigation graph, eight-tool dashboard, four-profile offline simulation, optional model path, masked bilingual reports and CI. This entry identifies a source revision and makes no assertion of a published GitHub Release.
