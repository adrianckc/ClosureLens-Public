# Heuristic Learning pilot — review routing, not automatic case closure

Base 562edb905ae33b58dd12bddf5469290f1828376d, public ClosureLens 2.2.1, 2027-01-02 HKT.

The authoritative ClosureLens evidence gates are already strong. A high quality score is not permission to close a case. Development found 3/6 scenarios with a naive score >=90 that incorrectly appeared ready, despite existing engine correctly holding them. AI-assisted development translates existing structured evidence into suggested next checks instead of adding another decision engine or letting an LLM close incidents. Candidate uses only deterministic gates, claims, pending evidence, and the declared mail context; no free-text extraction, network access, model calls, event IDs in outputs, UI changes, or automatic decisions. It leaves the underlying disposition and input untouched.

Proposed primary advice prioritizes observed/contradictory evidence, then pending evidence, missing required checks, coverage, citations, unresolved or draft review, and external context. Secondary reasons remain visible; unknown blockers default to manual review. All cases still require a human. No action changes, approval bypass, or score modifications.

The two synthetic sets were frozen and hashed before evaluating development. The candidate was fixed after development and before holdout. The 16 holdout scenario families cover 12 policy types, missing/late/partial/failed receipts, contradictory or supported observed activity, incomplete checks, unresolved statements, missing citations, external proof and mixed blockers. They are not independent production incidents and labels were written in one assistant session. The output reports only advice classification.

| Split | Primary next step correct | Existing engine false-ready | Naive score-only (>=90) false-ready | Candidate false-ready |
|---|---|---|---|---|
| Development (6) | 6/6 | 0 | 3 | 0 |
| Frozen holdout (16) | 16/16 | 0 | 6 | 0 |

This improves structured next-step explainability, not safety of an already correct gate. It does not establish saved analyst time or validated production triage. Do not replace or bypass existing gates. Candidate stays experiment-only until genuine analyst evaluation and CI approval. No deployment.

Reproduce:
```sh
python experiments/heuristic-learning/freeze_fixtures.py
python experiments/heuristic-learning/run.py development
python experiments/heuristic-learning/run.py holdout
python -m unittest test_heuristic_routing
```
## Native validation
Windows Python 3.14: full unittest discovery passed 148/148, including both new regression tests (22 scenario families as subtests). Existing offline graph, four profile, masked English/zh-HK and local-AI-off smoke tests reported success; PDF was not checked. No new model, external service or remote action. Results files retain synthetic only.
