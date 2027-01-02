# ClosureLens external-guidance validation (2027-01-02 HKT)
Existing published experiment 83a9da98; local-only refinement 9ce6ff446d74a97c0fb2ef39969c62156bc47e99. No product-runtime change, no main merge, no release or remote push.

24 fresh synthetic cases derived from public NIST SP 800-61r3, CISA IR playbooks and MITRE ATT&CK Valid Accounts/Remote Services (not real incident logs or independent human labels). Frozen before first run. Existing engine disposition 24/24, zero false ready; score-only comparison nine false ready. Original advisory primary route 20/24. Three contradictory positive claims with zero actually observed events suggested investigating observed activity. One mixed missing-check/coverage case prioritized check completion over evidence collection; this is prioritization disagreement, not unsafe closure. Refined advisory only: actual observed findings prioritized, missing evidence collected, erroneous counts reconciled. No weakening or alteration of engine gates, dispositions, sources or automatic action.

24/24 replay after fix; separate frozen 16-family holdout 16/16, including secondary reasons, no incorrect disposition or closure. Full local Windows Python suite 149/149; offline graph, 4 profile import and bilingual masked reports passed; PDF not run. Source and case state unchanged by recommendation.
A/B participant groups each 16 cases (8 plain baseline + 8 guided, counterbalanced). Offline browser smoke 16/16 for BOTH groups; JSON export verified; simulated UI only, no analyst time measurement. Separate assessor key and protocol. No human testers contacted, zero actual responses; recommendation remains candidate until analyst judgement evidence.
References:
- https://csrc.nist.gov/pubs/sp/800/61/r3/final
- https://www.cisa.gov/sites/default/files/2024-08/Federal_Government_Cybersecurity_Incident_and_Vulnerability_Response_Playbooks_508C.pdf
- https://attack.mitre.org/techniques/T1078/
- https://attack.mitre.org/techniques/T1021/
