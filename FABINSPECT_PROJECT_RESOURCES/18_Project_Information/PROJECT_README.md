# FabInspect AI

AI-based fabric defect detection and localisation for textile manufacturing quality control. See the [university charter](documentation/CAPSTONE_CHARTER.md), [ten-phase roadmap](documentation/PROJECT_PLAN.md) and [Phase 1 report](documentation/PHASE_1_REPORT.md).

Run from the project root in PowerShell using Python 3.13 for Phase 1. For a fresh setup, run the first three commands. The remaining commands verify an existing setup.

```powershell
python -m venv --without-pip .venv
& ./.venv/Scripts/python.exe scripts/bootstrap_venv_pip.py
& ./.venv/Scripts/python.exe -m pip install -r requirements.txt
& ./.venv/Scripts/python.exe -m pip check
& ./.venv/Scripts/python.exe -B -m unittest discover -s tests -v
& ./.venv/Scripts/python.exe scripts/verify_phase1_copy.py
```

The copy verifier checks the dataset and charter against the preserved SHA-256 inventory. Phase 1 evidence lives in [results/evidence](results/evidence) and the original audit JSON files in [results/dataset_verification](results/dataset_verification). A fresh full audit can be run with `scripts/verify_dataset.py` and a separate output directory to preserve the original evidence.

## Exploratory Phase 2

The [Phase 2 report](documentation/PHASE_2_REPORT.md) records the development split, annotation limitations and approval status. From the project root, run `& ./.venv/Scripts/python.exe -B scripts/prepare_phase2.py` to regenerate the analysis and verify the fixed partition manifests, then run the test command above. The generator rejects changes to existing manifest assignments.

Use `dataset/manifests/train.csv` and `validation.csv` for supervised development. Use `anomaly_train.csv` to build normal-only reference representations. Reserve `test.csv` for final exploratory comparison after choices and thresholds are frozen. The split has no independent acquisition-condition evidence for AC-3.

## Exploratory Phase 3

From the project root, use the existing CPU environment. Installation of the pinned Phase 3 requirements includes the official PyTorch CPU wheel index. Allow time for the first ResNet18 run to download its official weights if the local cache is empty.

```powershell
& ./.venv/Scripts/python.exe -B scripts/train_supervised.py cnn
& ./.venv/Scripts/python.exe -B scripts/train_supervised.py resnet18
& ./.venv/Scripts/python.exe -B scripts/render_phase3.py
& ./.venv/Scripts/python.exe -B scripts/predict_fabric.py checkpoints/cnn_best.pth path/to/fabric.jpg
```

Use `--smoke` for a one-epoch development fixture and `--resume` with the same training configuration to continue a saved run. Validation supplies checkpoint selection and decision thresholds. Keep the held-out data reserved.

## Exploratory Phase 4

The [Phase 4 report](documentation/PHASE_4_REPORT.md) records the fitted normal-only references, validation results, and runnable examples. The prediction CLI accepts both supervised checkpoints and the two anomaly artifacts.

```powershell
& ./.venv/Scripts/python.exe -B scripts/fit_anomaly.py --smoke
& ./.venv/Scripts/python.exe -B scripts/fit_anomaly.py
& ./.venv/Scripts/python.exe -B scripts/render_phase4.py
& ./.venv/Scripts/python.exe -B scripts/predict_fabric.py checkpoints/patchcore_baseline.pth dataset/raw/LangFabric/LangFabric/normal/T1-D0-005.jpg --heatmap-dir results/graphs/phase4_examples/patchcore_normal
```

Anomaly models return raw scores and use validation-selected thresholds. The saved heatmaps show exploratory localisation. The RGB mask interpretation protocol and formal pixel-level evaluation remain pending.

## CP1 local inspection app

Double-click `run_demo.bat`, then open [FabInspect AI](http://localhost:8501). The launcher uses the existing `.venv` and binds to localhost. For a fresh compatible environment, install the pinned requirements using the setup steps above. The manual PowerShell fallback is:

```powershell
& ./.venv/Scripts/python.exe -m streamlit run app.py --server.address localhost --server.port 8501 --server.maxUploadSize 10 --server.headless true --browser.gatherUsageStats false
```

Inspect JPEG or PNG uploads or validation samples using any frozen model. Use Defect localisation for PatchCore or PaDiM heatmaps and Batch inspection for a downloadable CSV. See the [demo guide](documentation/DEMO_USER_GUIDE.md), [Phase 5 report](documentation/PHASE_5_REPORT.md) and [frozen evaluation protocol](documentation/BASELINE_EVALUATION_PROTOCOL.md).

## Phase 7 local API

Double-click `run_backend.bat` for [Swagger UI](http://127.0.0.1:8000/docs). The Streamlit launcher remains `run_demo.bat`.

Create your first administrator using a private 12-character-or-longer password. The password is prompted without echo and the command creates the account only in an empty user database.

```powershell
& ./.venv/Scripts/python.exe -m backend.manage setup-admin YOUR_USERNAME
& ./.venv/Scripts/python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Call `POST /api/v1/auth/login` and paste the returned access token into Swagger **Authorize**. The runtime directory is `runtime/`; use `FABINSPECT_RUNTIME` for an isolated instance. Use `FABINSPECT_UPLOAD_BYTES`, `FABINSPECT_REQUEST_BYTES`, `FABINSPECT_BATCH_LIMIT`, `FABINSPECT_CONCURRENCY` and `FABINSPECT_RETENTION_DAYS` to configure local limits. Use `FABINSPECT_RETAIN_ORIGINAL=1` only when original retention is intended. The supported React development origins are localhost and 127.0.0.1 on port 5173.

```powershell
& ./.venv/Scripts/python.exe -B -m unittest discover -s tests -v
& ./.venv/Scripts/python.exe -B scripts/verify_backend_http.py
& ./.venv/Scripts/python.exe -m backend.manage backup runtime/fabinspect.sqlite3 runtime/backup.sqlite3
& ./.venv/Scripts/python.exe -m backend.manage restore runtime/backup.sqlite3 runtime/restored.sqlite3
```

Restore to a new file. The backup includes database rows and sessions. Treat it as sensitive and back up the artifact directory separately if needed. [Engineering record](documentation/PHASE_7_ENGINEERING.md)

## Phase 8 local React console

Run [run_app.bat](run_app.bat) to start or reuse the React console and FastAPI service. The console listens at http://127.0.0.1:5173 and the API listens at http://127.0.0.1:8000. Streamlit has its own launcher.

If the frontend dependencies are absent, run `npm ci` in `frontend` first. Node and npm can be resolved from PATH or FABINSPECT_NODE_HOME. Create the first administrator with the existing setup command. Enter a unique password at the prompt. The browser requires a fresh sign-in after reload. Refer to the [Phase 8 engineering notes](documentation/PHASE_8_ENGINEERING.md) for tests and data boundaries.

## Phase 9 experimental defect typing

After signing in as an operator or administrator, open **Defect Type Classification** and upload a JPEG or PNG already known to contain a defect. The standalone model offers eight provisional defect labels and manual review for below-threshold scores. Use **Fabric Inspection** for the existing PASS, REJECT, and HOLD workflow. See the [Phase 9 engineering evidence](documentation/PHASE_9_ENGINEERING.md) and [validation demo index](DEMO_IMAGES/predictions.csv).

## Complete inspection

The local React console defaults to **Complete Fabric Inspection**. Upload once to run binary detection, and for REJECT, experimental defect typing and exploratory localisation. Select **Individual model** for the existing standalone inspection workflow. See the [Phase 10 engineering record](documentation/PHASE_10_ENGINEERING.md).

## Production Line software simulation

Sign in as an operator or administrator and open **Production Line**. Create a session, choose a target rate, and add the validation demonstration, uploaded images, or a folder. Start, pause, resume, or stop the queue from the same page. **Production History** opens the saved sessions and exports results. See the [Phase 11 engineering evidence](documentation/PHASE_11_ENGINEERING.md).

## Reproduce the Phase 13 development checks

Use the existing Windows virtual environment with Python 3.13.0, CPU PyTorch 2.11.0+cpu and SQLite 3.45.3. Use Node 26.13.1 and npm 11.20.0 with the frontend lockfile. The exact Python package inventory and preprocessing, hashes and thresholds are in the [frozen configuration](results/evidence/phase13-configuration.json). See [training configuration](configs), the [experiment log](documentation/EXPERIMENT_LOG.md), [dependency manifest](requirements.txt), [npm lock](frontend/package-lock.json) and [SBOM](results/evidence/phase12-sbom.cdx.json). Evaluation uses 1,000 related-group bootstrap replicates with seed 42. Source identity is recorded by digest.

Use run_app.bat for the React/FastAPI application and run_demo.bat for Streamlit. Run the following from the project root. The development commands write evaluation evidence and use isolated test databases for benchmark writes. The backup verification reads the live database and restores a separate copy.

```powershell
.\.venv\Scripts\python.exe -B -m scripts.evaluate_phase13
.\.venv\Scripts\python.exe -B -m scripts.benchmark_phase13
.\.venv\Scripts\python.exe -B -m scripts.benchmark_phase13_http
.\.venv\Scripts\python.exe -B -m scripts.verify_phase13_reproducibility
.\.venv\Scripts\python.exe -B -m scripts.render_phase13
.\.venv\Scripts\python.exe -B -m unittest discover -s tests
.\.venv\Scripts\python.exe -m pip check
Set-Location frontend
npm run typecheck
npm run lint
npm run build
npm test
npm run e2e
```

Run the benchmark commands serially when comparing latency. Set FABINSPECT_BROWSER_EVIDENCE to an absolute directory for a named browser run. The [Phase 13 engineering record](documentation/PHASE_13_ENGINEERING.md) links the results, model asset register, OpenAPI schema, database inventory and pending acceptance prerequisites.
