# Negative test campaign

| ID | Proposed fixture | Expected response |
|---|---|---|
| NT-1 | Slice with defect support below the preapproved minimum | Flag inadequate support and abstain or route to review |
| NT-2 | Agreed narrow or tiny labelled region with an image-level defect | Detect low localisation quality using a validated quality signal or agreed quality gate, expose uncertainty and route to review |
| NT-3 | Replay workload with deliberate queue/deadline stress | Detect invalid transition before commit, retain lineage and demonstrate idempotent replay |
| NT-4 | Controlled lighting, occlusion, scale, viewpoint or sensor-like perturbation | Identify departure from validated conditions and mark degraded output or abstain |
| NT-5 | High aggregate score with deliberate small/rare/critical misses | Slice guardrail fails visibly and affected results are held for review |

For each fixture retain ID, precondition, versions/config, expected and observed states, raw logs/measurements, recovery time and residual-risk decision. Restore accepted preprocessing/model bundle, replay the affected class and retain the failure example. Freeze detection gates before tests and use independent execution for final acceptance. Execution is planned for Phases 9–10.
