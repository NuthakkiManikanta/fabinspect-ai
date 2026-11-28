# Source code index

The snapshot preserves the original working source. It omits runtimes, private configuration, datasets, databases, trained weights, caches and dependency installations. See the master asset inventory for tests, configs, dependencies, launchers and other source modules.

### [ai_engine/data/preprocessing.py](source/ai_engine/data/preprocessing.py)

Validate and transform source pixels. Original path is [project/ai_engine/data/preprocessing.py](../../ai_engine/data/preprocessing.py). Language is Python.

- Main symbols — `load_manifest`, `load_rgb`, `Transform`, `_training_counts`, `class_weights`, `batches`
- Inputs — JPEG/PNG; frozen split metadata
- Outputs — Resized RGB, arrays and split assignment
- Dependencies — Pillow, NumPy
- Feature — Dataset ingest

### [ai_engine/data/supervised.py](source/ai_engine/data/supervised.py)

Normalise RGB to CHW tensor. Original path is [project/ai_engine/data/supervised.py](../../ai_engine/data/supervised.py). Language is Python.

- Main symbols — `TensorTransform`
- Inputs — Prepared RGB image and transform
- Outputs — Float32 Torch tensor
- Dependencies — NumPy, PyTorch
- Feature — Binary training/inference

### [ai_engine/models/supervised.py](source/ai_engine/models/supervised.py)

Define CNN and binary ResNet18. Original path is [project/ai_engine/models/supervised.py](../../ai_engine/models/supervised.py). Language is Python.

- Main symbols — `FabricCNN`, `FabricResNet`, `build_model`
- Inputs — Batch of normalized tensors
- Outputs — Binary logits
- Dependencies — torch, torchvision
- Feature — Binary detection

### [ai_engine/models/anomaly.py](source/ai_engine/models/anomaly.py)

Extract spatial features and compute anomaly statistics. Original path is [project/ai_engine/models/anomaly.py](../../ai_engine/models/anomaly.py). Language is Python.

- Main symbols — `SpatialBackbone`, `patch_embeddings`, `padim_embeddings`, `coreset`, `nearest_distances`, `GaussianMoments`, `mahalanobis`, `smooth_maps`, `score_maps`
- Inputs — Normal or query RGB tensors and fitted parameters
- Outputs — Embeddings, scalar scores and raw maps
- Dependencies — torch, torchvision
- Feature — PatchCore and PaDiM

### [ai_engine/models/enhanced.py](source/ai_engine/models/enhanced.py)

Fuse deep and texture descriptor streams. Original path is [project/ai_engine/models/enhanced.py](../../ai_engine/models/enhanced.py). Language is Python.

- Main symbols — `grey_image`, `lbp_histograms`, `gabor_kernels`, `gabor_descriptors`, `FeatureStream`, `embedding_parameters`, `fuse`, `image_scores`, `enhanced_maps`
- Inputs — ResNet stages, query tensors, fitted state
- Outputs — Enhanced score and spatial grid
- Dependencies — PyTorch, anomaly core
- Feature — Enhanced PatchCore

### [ai_engine/training/supervised.py](source/ai_engine/training/supervised.py)

Fit and validate binary detectors. Original path is [project/ai_engine/training/supervised.py](../../ai_engine/training/supervised.py). Language is Python.

- Main symbols — `FabricDataset`, `sha256`, `atomic_json`, `save_checkpoint`, `load_checkpoint`, `select_training_rows`, `development_rows`, `loader`, `extract_features`, `run_epoch`, `train`
- Inputs — Training and validation manifests, config
- Outputs — Checkpoints and recorded metrics
- Dependencies — PyTorch, transforms and metrics
- Feature — Supervised training

### [ai_engine/training/anomaly.py](source/ai_engine/training/anomaly.py)

Fit normal-only reference models. Original path is [project/ai_engine/training/anomaly.py](../../ai_engine/training/anomaly.py). Language is Python.

- Main symbols — `development_data`, `check_reference`, `fit`, `validate`, `run`
- Inputs — Frozen normal samples, development validation, config
- Outputs — Memory bank or Gaussian state plus validation scores
- Dependencies — PyTorch and spatial models
- Feature — Anomaly fitting

### [ai_engine/training/enhanced.py](source/ai_engine/training/enhanced.py)

Run bounded enhanced ablations and final fitting. Original path is [project/ai_engine/training/enhanced.py](../../ai_engine/training/enhanced.py). Language is Python.

- Main symbols — `split_development`, `reference_subset`, `feature_key`, `fit_variants`, `score_variants`, `read_tags`, `probabilities`, `calibrate`, `calibration_report`, `configuration_metrics`, `construct_batches`, `run`
- Inputs — Normal reference images and grouped development data
- Outputs — Selected artifact, ablation results, calibration
- Dependencies — Enhanced model and evaluation code
- Feature — Research

### [ai_engine/inference/inspection.py](source/ai_engine/inference/inspection.py)

Decode uploads and normalise predictor responses. Original path is [project/ai_engine/inference/inspection.py](../../ai_engine/inference/inspection.py). Language is Python.

- Main symbols — `loadable_models`, `validation_samples`, `decode_image`, `inspect_fabric`, `inspect_batch`, `csv_export`, `image_png`
- Inputs — Image bytes, model and predictor provider
- Outputs — HOLD/PASS/REJECT, previews and CSV
- Dependencies — Pillow and local predictors
- Feature — Streamlit and individual inspection

### [ai_engine/inference/anomaly.py](source/ai_engine/inference/anomaly.py)

Score and restore anomaly maps. Original path is [project/ai_engine/inference/anomaly.py](../../ai_engine/inference/anomaly.py). Language is Python.

- Main symbols — `AnomalyPredictor`, `open_predictor`, `scalar_result`, `save_visuals`
- Inputs — Trusted checkpoint and fabric image
- Outputs — Raw score, spatial grid and rendered maps
- Dependencies — Torch, SciPy, Pillow
- Feature — Localisation

### [ai_engine/inference/defect_type.py](source/ai_engine/inference/defect_type.py)

Load frozen ResNet18 type head and apply abstention. Original path is [project/ai_engine/inference/defect_type.py](../../ai_engine/inference/defect_type.py). Language is Python.

- Main symbols — `preprocess`, `backbone`, `policy`, `Predictor`
- Inputs — Fabric image bytes and trusted eight-class artifact
- Outputs — Provisional label or Unknown and score
- Dependencies — Torch, torchvision
- Feature — Type classification

### [backend/main.py](source/backend/main.py)

Construct FastAPI application and routes. Original path is [project/backend/main.py](../../backend/main.py). Language is Python.

- Main symbols — `failure`, `RequestControls`, `create_app`, `public_user`, `limits`, `login_route`, `logout`, `me`, `users`, `create_user`, `models`, `comparison`
- Inputs — HTTP requests and local application settings
- Outputs — Validated JSON, protected files and exports
- Dependencies — FastAPI, SQLAlchemy and service modules
- Feature — API

### [backend/security.py](source/backend/security.py)

Check credentials, roles and session state. Original path is [project/backend/security.py](../../backend/security.py). Language is Python.

- Main symbols — `Credentials`, `add_user`, `audit`, `digest`, `LoginLimiter`, `login`, `current_user`, `roles`
- Inputs — Login, bearer credential and stored account data
- Outputs — Session/user principal or denial
- Dependencies — FastAPI, Argon2, SQLite
- Feature — Authentication

### [backend/database.py](source/backend/database.py)

Define schema, sessions and migration/backup routines. Original path is [project/backend/database.py](../../backend/database.py). Language is Python.

- Main symbols — `utc`, `Base`, `User`, `Token`, `Batch`, `Inspection`, `Event`, `Audit`, `Database`, `copy_database`
- Inputs — Configured SQLite path and transactions
- Outputs — Durable tables and offline backup
- Dependencies — SQLAlchemy, sqlite3
- Feature — Persistence

### [backend/complete_inspection.py](source/backend/complete_inspection.py)

Orchestrate detection, typing and localisation. Original path is [project/backend/complete_inspection.py](../../backend/complete_inspection.py). Language is Python.

- Main symbols — `complete`
- Inputs — Image bytes and model providers
- Outputs — Decision, secondary status, preview and maps
- Dependencies — Inference modules
- Feature — Complete Inspection

### [backend/production.py](source/backend/production.py)

Queue and run simulated inspections. Original path is [project/backend/production.py](../../backend/production.py). Language is Python.

- Main symbols — `SessionSettings`, `execute`, `change`, `event`, `owned`, `close_session`, `recover_production`, `Worker`, `add_inputs`, `validation_demo`, `create`, `enqueue`
- Inputs — Session controls and validated input images
- Outputs — Queue states, linked inspections and CSV
- Dependencies — FastAPI, SQLite, worker loop
- Feature — Production Line

### [frontend/src/App.tsx](source/frontend/src/App.tsx)

Register and gate application routes. Original path is [project/frontend/src/App.tsx](../../frontend/src/App.tsx). Language is TypeScript.

- Main symbols — `Dashboard`, `ModelsPage`, `ResearchPage`, `SystemPage`, `BatchPage`, `HistoryPage`, `InspectionDetail`, `InspectionPage`, `SettingsPage`, `UsersPage`, `DefectTypesPage`, `ProductionHistory`
- Inputs — SPA navigation and session state
- Outputs — Rendered protected workflows
- Dependencies — React, React Router
- Feature — Navigation

### [frontend/src/api.ts](source/frontend/src/api.ts)

Send client API and protected artifact requests. Original path is [project/frontend/src/api.ts](../../frontend/src/api.ts). Language is TypeScript.

- Main symbols — `ApiError`, `localPath`, `request`, `makeClient`, `authenticate`, `download`
- Inputs — Endpoint, data and session credential
- Outputs — Typed API data, files or errors
- Dependencies — Fetch API
- Feature — API integration

### [frontend/src/workflows.tsx](source/frontend/src/workflows.tsx)

Render complete, individual and batch upload workflows. Original path is [project/frontend/src/workflows.tsx](../../frontend/src/workflows.tsx). Language is TypeScript.

- Main symbols — `accepted`, `validFile`, `historyQuery`, `Dropzone`, `useInputs`, `FormStatus`, `ModeSelect`, `InspectionPage`, `BatchPage`, `initialFilters`, `HistoryPage`, `InspectionDetail`
- Inputs — User-selected image or batch and model
- Outputs — Reviewable report and exports
- Dependencies — React, API client
- Feature — Inspection

### [frontend/src/DefectTypes.tsx](source/frontend/src/DefectTypes.tsx)

Operate the experimental type classifier. Original path is [project/frontend/src/DefectTypes.tsx](../../frontend/src/DefectTypes.tsx). Language is TypeScript.

- Main symbols — `DefectTypeResult`, `DefectTypesPage`
- Inputs — Defective JPEG or PNG
- Outputs — Type score, status and Unknown
- Dependencies — React, API client
- Feature — Defect Type Classification

### [frontend/src/Production.tsx](source/frontend/src/Production.tsx)

Control sessions and display history and live trends. Original path is [project/frontend/src/Production.tsx](../../frontend/src/Production.tsx). Language is TypeScript.

- Main symbols — `actions`, `names`, `Stats`, `Conveyor`, `Charts`, `ProductionLine`, `Live`, `useOptionalProduction`, `ProductionHistory`
- Inputs — Operator controls and polling results
- Outputs — Conveyor, summaries and production exports
- Dependencies — React, API client
- Feature — Production monitoring

### [scripts/train_defect_type.py](source/scripts/train_defect_type.py)

Fit the eight-way classifier head. Original path is [project/scripts/train_defect_type.py](../../scripts/train_defect_type.py). Language is Python.

- Main symbols — `embed`, `metrics`, `threshold_for`, `chart`, `main`
- Inputs — Grouped provisional training and validation
- Outputs — Checkpoint, saved policy and epoch metrics
- Dependencies — Torch, sklearn and dataset rules
- Feature — Experimental typing

### [scripts/prepare_phase2.py](source/scripts/prepare_phase2.py)

Prepare grouping and frozen data partitions. Original path is [project/scripts/prepare_phase2.py](../../scripts/prepare_phase2.py). Language is Python.

- Main symbols — `fingerprint`, `groups`, `assign`, `scan`, `write_manifest`, `bar_chart`, `examples`, `defect_texture_chart`, `main`
- Inputs — Original dataset inventory and phase configuration
- Outputs — Development manifests, plots and audit
- Dependencies — Pillow, NumPy and preprocessing
- Feature — Dataset partitioning

### [scripts/evaluate_phase13.py](source/scripts/evaluate_phase13.py)

Evaluate fixed development-only models. Original path is [project/scripts/evaluate_phase13.py](../../scripts/evaluate_phase13.py). Language is Python.

- Main symbols — `write`, `digest`, `manifest`, `freeze`, `detection`, `interval`, `ci`, `wilson`, `typing`, `plot`, `main`
- Inputs — Frozen validation set and six checkpoints
- Outputs — Metrics, intervals, predictions and plots
- Dependencies — Torch, sklearn and Matplotlib
- Feature — Development evaluation

### [app.py](source/app.py)

Run Streamlit exploratory inspection and documentation pages. Original path is [project/app.py](../../app.py). Language is Python.

- Main symbols — `load_model`, `get_model`, `get_samples`, `read_json`, `comparison`, `comparison_table`, `graph`, `model_choice`, `sample_payload`, `show_prediction`, `inspection_page`, `dashboard`
- Inputs — User files, model selection and local assets
- Outputs — Inspection UI and export
- Dependencies — Streamlit and inference modules
- Feature — Prototype
