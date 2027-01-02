# ClosureLens offline analyst A/B trial — 2027-01-02

[Download the participant ZIP](ClosureLens-SOC-Human-Trial-Participant.zip). SHA-256: 9949735ff01dc3e426dcbe70c429d6d4c6564c2f9bd896d989546bed515fa6af. Source prototype 9ce6ff446d74a97c0fb2ef39969c62156bc47e99; includes routing refinement only. This is not a product release or production/runtime integration.

Extract the archive and open **one** assigned group HTML in Edge or Chrome (A or B, not both). Same 16 independent synthetic cases per group with counterbalanced 8 baseline / 8 guided. Each case times the review task, requests the first action, disposition, rationale and confidence. No automatic closure or network. Export the JSON when finished and submit privately to the assessor. Never use real incident data or personal identities. The scoring key must be kept separate; do not consult the source test answers before completing the trial. The assessor-only ZIP was supplied separately and is not redistributed here.

[Validation report](VALIDATION-REPORT.md) records 24/24 replay after refinement, fresh 16/16 and full Windows 149/149 suite. Offline automated browser run verified both 16-case flows and JSON downloads; no actual participant has been measured. Original safety gate and stable version remain unchanged. Human usability/time benefit is unverified.

Shared project design: [Heuristic Learning guidance](https://github.com/adrianckc/MissedSignal-Public/blob/candidate/heuristic-design-20270102/experiments/heuristic-learning/DESIGN-DIRECTION.md).
