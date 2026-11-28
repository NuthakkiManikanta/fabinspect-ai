# Phase 8 frontend engineering

## Architecture and navigation

```mermaid
flowchart LR
    Browser["React routes, auth and preferences"]
    Proxy["Local Vite server and API proxy"]
    API["FastAPI authentication, inspection and research"]
    DB["SQLite and protected runtime assets"]
    Models["Verified checkpoints and frozen thresholds"]
    Evidence["Allowlisted development evidence"]
    Browser --> Proxy --> API
    API --> DB
    API --> Models
    API --> Evidence
```

Login leads to Dashboard. Operator and administrator routes expose Fabric Inspection, Defect Localisation and Batch Inspection. History, Inspection Details, Model Comparison, Research & Dataset and Settings are available to authenticated roles with server-side ownership scoping. System Monitoring and User Management require administrator access. An unknown authenticated URL shows the 404 page.

## Objective-to-requirement and test mapping

| Objective | Implementation and API contract | Verification |
|---|---|---|
| Operational screening | Registry and upload limits, multipart image inspection, saved decision scores and thresholds | Playwright five-model JPEG/PNG uploads, corrupt-image HOLD and frontend result tests |
| Exploratory localisation | Authenticated responses for heatmaps, overlays, raw arrays and optional retained originals | Playwright image decode and same-image comparison. RGB mask semantics and quantitative validation remain open. |
| Traceability | Batch endpoints, paginated inspection history and scoped CSV | Playwright batch, history and download checks plus backend persistence and validation tests |
| Research visibility | Allowlisted summary JSON and fixed figure routes | Backend regression checks and Playwright research and model screens |
| Local security and operation | API login, bearer in React memory, scoped user data, status polling, role-based navigation | Backend permission, expiry and logout tests plus browser role and outage checks |
| Usable console | Responsive routes, keyboard focus, form labels, error handling and stored display preferences | Playwright viewport and axe checks, frontend automated tests and build |

## Decisions and threat model

The local same-origin proxy keeps the API address out of UI request construction. The API enforces access independently of the routes the browser displays. Session tokens live in React memory and travel in Authorization headers. Theme and model preferences are the only browser storage keys. A reload requires reauthentication. Local HTTP assumes a trusted workstation. A desktop user who controls the browser can inspect its memory and network activity. Stronger deployment transport and distribution belong to the next authorised phase.

Protected figures and inspection assets use fixed server-side lookups. The client revokes image and export object URLs. Request errors distinguish a session expiry, permissions, unavailability and a persisted HOLD. Interrupted uploads require checking history before retrying. Original image retention follows the backend setting. A model card reports research limitations alongside readiness. Browser test fixtures use a separate SQLite runtime and verified development images.

## Reproduction and responsible AI register

Use the existing project Python environment. Run `npm ci`, `npm run build`, `npm run lint`, `npm test` and `npm run e2e` from the frontend directory. The Playwright config uses installed Microsoft Edge on this workstation and creates isolated API and frontend servers. Run `.venv/Scripts/python.exe -B -m unittest discover -s tests -v` and `.venv/Scripts/python.exe -B -m scripts.phase8_integrity` from the project root. The latter inventories raw file metadata and hashes versioned inputs without rehashing raw image contents.

Codex assisted with frontend code, defensive tests, integration, verification and documentation. Evidence files record actual runs. University approvals, stakeholder evidence, formal pixel-level validation and independent acceptance remain pending.
