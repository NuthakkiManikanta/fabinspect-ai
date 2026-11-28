# Exploratory Phase 8 verification

## Local application

The React console runs at http://127.0.0.1:5173. FastAPI runs at http://127.0.0.1:8000. The combined launcher starts or reuses both and checks the React API proxy. The separate Streamlit launcher remains available. Node.js 26.13.1 and npm 11.20.0 were used. Use the existing administrator or run `.venv/Scripts/python.exe -m backend.manage setup-admin YOUR_USERNAME` from the project directory. A unique password is entered at the prompt.

The console includes Sign-in, Dashboard, Fabric Inspection, Defect Localisation, Batch Inspection, Inspection History, Inspection Details, Model Comparison, Research & Dataset, System Monitoring, User Management and Settings. It also includes a local 404 and a rendering error boundary. FastAPI owns authentication, authorisation, validation, decisions, persistence and downloads. React holds the session in memory. The browser test database is isolated from the normal runtime.

## Model observations

The normal validation image T1-D0-005.jpg and the defective validation image T1-D12-032.jpg encoded as PNG were uploaded to each model in Edge. All ten requests produced a saved decision. The results show integration behavior and include three false rejects and two missed defects across the five models.

| Model | Saved threshold | Normal JPEG | Defective PNG |
|---|---:|---|---|
| Custom CNN | 0.0494 | PASS | PASS |
| ResNet18 | 0.3253 | PASS | REJECT |
| PatchCore | 2.2894 | REJECT | PASS |
| PaDiM | 8.6007 | REJECT | REJECT |
| Enhanced PatchCore | 1.4079 | REJECT | REJECT |

See the [raw browser results](../results/evidence/phase8-browser-inspections.json) for exact scores, thresholds and probability fields. The anomaly models produced decodable heatmaps and overlays. PatchCore and Enhanced PatchCore also ran on the same image for comparison. A corrupt upload produced HOLD. The mixed batch returned one PASS, one REJECT and one HOLD. The browser downloaded batch and history CSV files derived from the test database.

## Browser checks

The browser verified sign-in, invalid credentials, protected routing, viewer restrictions, logout, session expiry, an actual isolated API outage, persisted history, details, search, pagination and CSV downloads. The dashboard had zero axe violations under the configured WCAG 2 A/AA and WCAG 2.1 AA rule tags. Tablet at 768 px and mobile at 390 px passed the horizontal overflow and navigation checks. [Browser summary](../results/evidence/phase8-browser-summary.json) · [Tablet](../results/evidence/phase8-768.png) · [Mobile](../results/evidence/phase8-390.png)

## Engineering checks

- [Python regression output](../results/evidence/phase8-regression.txt), 56 passed, including all 55 prior tests and a new authenticated research and limits test.
- [Vitest](../results/evidence/phase8-vitest.txt), 10 passed. [TypeScript and bundle](../results/evidence/phase8-build.txt) and [ESLint](../results/evidence/phase8-lint.txt).
- [npm audit](../results/evidence/phase8-npm-audit.json) returned zero vulnerabilities in the audited dependency tree. [pip check](../results/evidence/phase8-pip-check.txt) found no broken requirements. Phase 7 Python advisory limitations remain recorded in the [Phase 7 report](PHASE_7_REPORT.md).
- [Integrity record](../results/evidence/phase8-integrity.json) verifies checkpoint identity, digest and saved decision threshold for all five models, the charter checksum, baseline split hashes and the 13,358-file raw inventory count and modification times. Raw contents were not rehashed. Held-out images were not opened.
- [Browser log](../results/evidence/phase8-browser-verified.txt), [dashboard](../results/evidence/phase8-dashboard.png), [inspection](../results/evidence/phase8-inspection.png) and [localisation comparison](../results/evidence/phase8-localisation.png).

## Project boundaries

The Phase 8 source is in `frontend/src` with tests in `frontend/tests`. Backend additions are in `backend/main.py`, `backend/research.py` and `backend/schemas.py`. The local launchers are `run_app.bat` and `run_frontend.bat`. Research evidence uses versioned development aggregates and figures. Enhanced PatchCore remains exploratory. The multiclass and mask protocol questions, formal pixel-level validation, independent acceptance, and CP1 Gates 1 and 2 remain pending. The build still reports a large-bundle advisory. The backend supports account creation and role assignment at creation. Account activation controls are outside the current API. Phase 9 awaits authorisation.


