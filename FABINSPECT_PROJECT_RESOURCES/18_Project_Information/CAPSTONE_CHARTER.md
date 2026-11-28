Reference source
↗ mvtec.com
MVTec AD anomaly-detection benchmark
Strongest impact
Industry Impact
Technical domain
Visual Intelligence Systems
Read this before choosing the project
Two-semester capstone project charter
CP1 + CP2 · complete engineering system
Problem to solve
Manufacturing lines need to catch defects that are rare, varied and often unseen during training. The consequence is an unreliable visual result that can fail silently under realistic scene and sensor conditions.

Who benefits and what ownership is established
Primary beneficiaries are system operators and reliability engineers; the cited source establishes context or source custody but does not identify an operational problem owner. No sponsor, funder or supporting organisation for the KL student implementation is stated. The KL deployment stakeholder and operational decision owner must be confirmed before approval.

Final achievement required
Deliver an unsupervised visual-inspection system with defect localisation, deployed line-side and validated at image and pixel level.

Reference to reproduce in CP1
Implement a feature-memory anomaly detector (PatchCore) trained on normal images only.

Differentiating contribution in CP2
Add defect localisation (segmentation/heatmaps) and measure pixel-level accuracy. This is the O3 technical contribution that must be implemented, isolated and evaluated separately.

Complete final demonstration
Deploy as a line-side tool (edge inference) with an inspector UI.

Independent acceptance
Validate detection and localisation across product categories. The result must be independently checked under representative, boundary and failure conditions.

Why this is capstone-worthy
This is a two-semester culminating project because the team must establish the O2 reference “Feature-memory anomaly detector PatchCore trained on normal images”, design and evaluate the O3 contribution “Defect localisation segmentation/heatmaps”, integrate the O4 system “As a line-side tool edge inference with an inspector”, and defend the O5 result under independent, boundary and failure conditions.

Problem evidence and approval condition
Official contextual evidence requiring local problem validation
Evidence locator: MVTec AD anomaly-detection benchmark · Open cited source

What the source establishes: The cited source establishes the engineering context, technology or application area; it does not by itself prove that the exact local problem remains unresolved.

What the team must verify: Before implementation proceeds, reproduce the stated limitation with versioned evidence or attach a signed problem-validation record from a named stakeholder. If neither is achieved, replace or rescope the project.

Pictorial project specification
traceability chain
A. System / physical architecture — what the team must build and connect
reference evidence
candidate evidence
baseline result
candidate result
integrate
integrate
verify
INPUT
MVTec ADmulti-categoryindustrial…
mVTec AD (multi-categoryindustrial…
REFERENCE
Feature-memoryanomaly detectorPatchCore…
Implement a feature-memoryanomaly…
CONTRIBUTION
Defect localisationsegmentation/heatmaps
Add defect localisation(segmentation/heatmaps)…
INTEGRATION
Edge inference
Required subsystem in theintegrated…
INTEGRATION
As a line-side tooledge inference withan…
Deploy as a line-side tool(edge…
OPERATION
Visual DefectDetection forManufacturing…
Deliver an unsupervisedvisual-inspection…
ASSURANCE
Scene-boundary andcritical-miss tests
Exercise very few defectexamples…
Every arrow is an interface or evidence transfer that must be implemented and tested.
B. Validation architecture — how the team must prove the result
same evidence
same evidence
baseline
candidate
stress / challenge
pass / hold
INPUT
Independentacceptance evidence
Use unseen scenes, devices,sites…
REFERENCE
Feature-memoryanomaly detectorPatchCore…
O2 result measured underthe…
CONTRIBUTION
Defect localisationsegmentation/heatmaps
O3 contribution measuredwithout…
VERIFICATION
Image-level AUROC
image-level AUROC;pixel-level…
ASSURANCE
Thevisual-intelligencesystem…
Mandatory negative test:The…
OPERATION
Accept, revise orstop
Pass only when every targetand…
Every arrow is an interface or evidence transfer that must be implemented and tested.
Two-semester execution roadmap
Semester VII: problem + reference · Semester VIII: contribution + system + acceptance
Semester VII / Capstone Project I
O1
Validate the problem and freeze the engineering contract
Build the image pipeline and a supervised classification baseline where labels exist. Verify the beneficiary, source claim, system boundary, evidence access, interfaces, hazards and acceptance rules before implementation proceeds.

CP1 Gate 1 — the problem, scope, evidence and acceptance plan are approved.

Mandatory outcome and evidence
A baseline with reported defect-classification AUROC. Required evidence: source-to-claim map, stakeholder or reproduction evidence, requirements, architecture decision record, risk register and capture and annotation checks, geometry consistency, scene slices and confidence evidence.

O2
Build the reproducible reference and vertical slice
Implement a feature-memory anomaly detector (PatchCore) trained on normal images only. Compare at least two feasible reference approaches, select one through a documented trade-off and measure it under AC-1 and AC-4.

CP1 Gate 2 — a reproducible reference and an integrated vertical slice are demonstrated.

Mandatory outcome and evidence
An unsupervised detector flagging defects with reported AUROC. Deliver executable fixtures, an independent oracle, unit tests, resource profile, failure log and baseline values for image-level AUROC; pixel-level IoU / AUROC; inference latency; critical-scene failure rate (%).

Semester VIII / Capstone Project II
O3
Engineer and prove the differentiating contribution
Add defect localisation (segmentation/heatmaps) and measure pixel-level accuracy. Compare it with O2 using the same evidence and resource envelope; include ablation, sensitivity, trade-off or controlled experiments appropriate to the project.

CP2 Gate 3 — the contribution is technically defensible and its trade-offs are measured.

Mandatory outcome and evidence
Localised defect maps with pixel-level IoU/AUROC. Report baseline-versus-candidate results, uncertainty, condition-wise failures and a defensible positive or negative conclusion. Retain the selected configuration, experimental controls, raw evidence and a trace from each claim to its acceptance result.

O4
Integrate the complete operable system
Deploy as a line-side tool (edge inference) with an inspector UI. Connect the evidence path, reference and contribution, user or operator interface, configuration, security or safety controls, telemetry, degraded mode and recovery.

CP2 Gate 4 — the complete system operates normally, degrades safely and recovers.

Mandatory outcome and evidence
A deployed inspection tool with an operator interface. Every component and interface must have unit, integration and system evidence in a representative environment. Retain configuration, interface contracts, telemetry, degraded-mode behaviour and recovery proof.

O5
Complete independent acceptance and impact validation
Validate detection and localisation across product categories. Execute AC-1 to AC-4 and all 5 negative tests; obtain independent domain, stakeholder or technical review.

CP2 Final Gate — every target and guardrail passes, or the project is explicitly held or revised.

Mandatory outcome and evidence
A validation report on image- and pixel-level performance. Publish baseline, target and achieved values, limitations, residual risks, reproducibility package, operating guide, final report, demonstration video and individual contribution evidence.

Functional requirements
FR-1 — Ingest or acquire “MVTec AD multi-category industrial anomaly benchmark”; validate version, provenance, schema or protocol, units and project-specific quality gates before use.
FR-2 — Reproduce “Feature-memory anomaly detector PatchCore trained on normal images” through a one-command, one-protocol or one-test-run reference path with an independent expected-result oracle.
FR-3 — Implement “Defect localisation segmentation/heatmaps” as a separately testable subsystem whose configuration and evidence are versioned.
FR-4 — Implement and verify “Edge inference” and its input, output, error, configuration and telemetry contracts.
FR-5 — Implement and verify “As a line-side tool edge inference with an inspector” and its input, output, error, configuration and telemetry contracts.
FR-6 — Deliver “Visual Defect Detection for Manufacturing Quality Control” as the complete demonstrable result; no isolated notebook, model, function or dashboard counts as completion.
FR-7 — Detect the condition described by NT-1, invoke the documented safe or degraded response and retain recovery evidence.
Non-functional and domain-assurance requirements
NFR-1 — Performance: meet every accepted KPI target under AC-1 and AC-4, including tail values and resource cost where applicable.
NFR-2 — Reliability and recovery: pass every mandatory negative test; a critical failure cannot be hidden by an average.
NFR-3 — Domain assurance: Capture, geometry, annotation and transformation consistency shall be machine-checkable.
NFR-4 — Evidence quality: Small, rare and safety-critical objects or scenes shall be reported separately from aggregate accuracy.
NFR-5 — Maintainability: use version control, automated tests, documented interfaces, configuration validation and a clean-environment build or protocol.
NFR-6 — Operability: provide logs, measurements, health or quality indicators, operator guidance, degraded mode and a verified recovery procedure.
System boundary and permitted scope
Included
Reproducible reference: Implement a feature-memory anomaly detector (PatchCore) trained on normal images only
Differentiating contribution: Add defect localisation (segmentation/heatmaps) and measure pixel-level accuracy. This is the O3 technical contribution that must be implemented, isolated and evaluated separately
Integrated result: Deploy as a line-side tool (edge inference) with an inspector UI
Independent acceptance: Validate detection and localisation across product categories. The result must be independently checked under representative, boundary and failure conditions
Explicitly excluded
Production certification, universal generalisation and unattended high-stakes operation outside the validated envelope are out of scope.
A notebook, isolated model, single-function prototype, dashboard-only demonstration or unvalidated library integration.
Production certification, universal generalisation and unattended high-stakes operation outside the validated envelope.
An isolated notebook, model, function, dashboard or library integration without the complete operating and validation workflow.
Dependency assumption
Access to every required dataset, sample, device, tool, reviewer, licence and approval must be confirmed at the project-approval review; unavailable dependencies require an approved scope revision.
Team, prerequisites, tools and feasibility
Recommended team
A team of 3–4 students must assign named responsibility for image or scene evidence leadership, vision model and geometry leadership, application and deployment leadership, critical-case validation leadership in Visual Defect Detection for Manufacturing Quality Control; each member must own reviewable implementation and evidence.
Prerequisites
Computer vision, anomaly detection, edge deployment.
Principal tools
PatchCore / anomaly detection
PyTorch
segmentation head
edge inference
inspector UI
Facility / compute
GPU and storage for the declared image/video resolution; use tiling, sampling or a smaller model if the full corpus is infeasible. Principal access must include PatchCore / anomaly detection, PyTorch, segmentation head, edge inference.
Fallback path
Use a representative, leakage-resistant subset or tiled workflow while preserving scene diversity and the independent validation split. It may reduce scale but must retain O2, O3, O4 and O5.
Acceptance conditions
AC-1
Representative operation
Validate detection and localisation across product categories.
AC-2
Boundary and failure operation
Exercise very few defect examples; localisation harder than detection; line-side latency constraints.
AC-3
Independent acceptance evidence
Use unseen scenes, devices, sites or conditions and report small, rare and safety-critical cases separately.
AC-4
Frozen resource envelope
Use the same approved versions, workload, hardware or facility limits and resource budget for reference and final comparisons; principal tools are PatchCore / anomaly detection, PyTorch, segmentation head, edge inference.
KPI baseline, target, method and pass contract
ID	Measure	Baseline	Direction	Unit	Target / pass rule	Conditions	Measurement method	Guardrail
KPI-1	image-level AUROC	O2 reference measured with the same evidence, workload and resource envelope	higher is better	dimensionless	≥ 0.85 and ≥ O2 reference + 0.02	AC-1, AC-3	Use the leakage-resistant independent partition; report condition-wise values, 95% confidence intervals and the raw confusion or error evidence.	No critical subgroup, scene or operating condition may be hidden by an aggregate result.
KPI-2	pixel-level IoU / AUROC	O2 reference measured with the same evidence, workload and resource envelope	higher is better	dimensionless	≥ 0.85 and ≥ O2 reference + 0.02	AC-1, AC-3	Use the leakage-resistant independent partition; report condition-wise values, 95% confidence intervals and the raw confusion or error evidence.	No critical subgroup, scene or operating condition may be hidden by an aggregate result.
KPI-3	inference latency	O2 reference measured with the same evidence, workload and resource envelope	lower is better	s	p95 ≤ 0.80 × O2 reference at equal or better functional quality	AC-1, AC-4	Warm the system, run at least 30 measured trials per condition with a monotonic clock, and report p50, p95, p99 and failures.	The primary correctness, safety or quality metric may not regress by more than the approved non-inferiority margin.
KPI-4	critical-scene failure rate (%)	O2 reference measured with the same evidence, workload and resource envelope	lower is better	%	≤ 0.80 × O2 reference; no critical condition may be worse than the reference	AC-1, AC-3	Use the leakage-resistant independent partition; report condition-wise values, 95% confidence intervals and the raw confusion or error evidence.	No critical subgroup, scene or operating condition may be hidden by an aggregate result.
KPI-5	cross-condition performance gap (%)	O2 reference measured with the same evidence, workload and resource envelope	lower is better	%	≤ 0.80 × O2 reference; no critical condition may be worse than the reference	AC-1, AC-3	Use the leakage-resistant independent partition; report condition-wise values, 95% confidence intervals and the raw confusion or error evidence.	No critical subgroup, scene or operating condition may be hidden by an aggregate result.
KPI-6	Expected Calibration Error (ECE)	O2 reference measured with the same evidence, workload and resource envelope	lower is better	dimensionless	≤ 0.05 and no worse than the O2 reference	AC-1, AC-3	Use the leakage-resistant independent partition; report condition-wise values, 95% confidence intervals and the raw confusion or error evidence.	No critical subgroup, scene or operating condition may be hidden by an aggregate result.
Mandatory negative-test and recovery campaign
NT-1
The visual-intelligence system encounters very few defect examples during the Visual Defect Detection for Manufacturing Quality Control operating or validation workflow.
Trigger: Create a controlled fixture, sample, workload or operating condition that reproduces this failure: “The visual-intelligence system encounters very few defect examples during the Visual Defect Detection for Manufacturing Quality Control operating or validation workflow”.

Expected safe behaviour: The system must detect the condition, abstain or enter the approved degraded mode, label the affected result and prevent silent use outside the validated envelope.

Recovery: Restore the accepted preprocessing and model bundle; rerun the affected scene class and retain the failure example.

Evidence: Retain fixture or sample ID, precondition, version and configuration, expected versus observed result, logs or measurements, recovery time and residual-risk decision.

NT-2
The visual-intelligence system encounters localisation harder than detection during the Visual Defect Detection for Manufacturing Quality Control operating or validation workflow.
Trigger: Create a controlled fixture, sample, workload or operating condition that reproduces this failure: “The visual-intelligence system encounters localisation harder than detection during the Visual Defect Detection for Manufacturing Quality Control operating or validation workflow”.

Expected safe behaviour: The system must detect the condition, abstain or enter the approved degraded mode, label the affected result and prevent silent use outside the validated envelope.

Recovery: Restore the accepted preprocessing and model bundle; rerun the affected scene class and retain the failure example.

Evidence: Retain fixture or sample ID, precondition, version and configuration, expected versus observed result, logs or measurements, recovery time and residual-risk decision.

NT-3
The visual-intelligence system encounters line-side latency constraints during the Visual Defect Detection for Manufacturing Quality Control operating or validation workflow.
Trigger: Create a controlled fixture, sample, workload or operating condition that reproduces this failure: “The visual-intelligence system encounters line-side latency constraints during the Visual Defect Detection for Manufacturing Quality Control operating or validation workflow”.

Expected safe behaviour: The invalid record or state transition must be detected before silent commit; replay must be idempotent and lineage must remain complete.

Recovery: Restore the accepted preprocessing and model bundle; rerun the affected scene class and retain the failure example.

Evidence: Retain fixture or sample ID, precondition, version and configuration, expected versus observed result, logs or measurements, recovery time and residual-risk decision.

NT-4
Performance collapses under lighting, occlusion, scale, viewpoint or sensor changes in Visual Defect Detection for Manufacturing Quality Control.
Trigger: Create a controlled fixture, sample, workload or operating condition that reproduces this failure: “Performance collapses under lighting, occlusion, scale, viewpoint or sensor changes in Visual Defect Detection for Manufacturing Quality Control”.

Expected safe behaviour: The system must detect the condition, abstain or enter the approved degraded mode, label the affected result and prevent silent use outside the validated envelope.

Recovery: Restore the accepted preprocessing and model bundle; rerun the affected scene class and retain the failure example.

Evidence: Retain fixture or sample ID, precondition, version and configuration, expected versus observed result, logs or measurements, recovery time and residual-risk decision.

NT-5
The visual-intelligence system encounters average accuracy hides failure on small, rare or safety-critical targets in Visual Defect Detection for Manufacturing Quality Control during the Visual Defect Detection for Manufacturing Quality Control operating or validation workflow.
Trigger: Create a controlled fixture, sample, workload or operating condition that reproduces this failure: “The visual-intelligence system encounters average accuracy hides failure on small, rare or safety-critical targets in Visual Defect Detection for Manufacturing Quality Control during the Visual Defect Detection for Manufacturing Quality Control operating or validation workflow”.

Expected safe behaviour: The system must detect the condition, abstain or enter the approved degraded mode, label the affected result and prevent silent use outside the validated envelope.

Recovery: Restore the accepted preprocessing and model bundle; rerun the affected scene class and retain the failure example.

Evidence: Retain fixture or sample ID, precondition, version and configuration, expected versus observed result, logs or measurements, recovery time and residual-risk decision.

Evidence and reproducibility contract
Primary evidence
mVTec AD (multi-category industrial anomaly benchmark)
Protocol and quality
Version the cited evidence and project inputs, reproduce “Implement a feature-memory anomaly detector (PatchCore) trained on normal images only”, implement “Add defect localisation (segmentation/heatmaps) and measure pixel-level accuracy”, and compare both under AC-1 to AC-4 without changing the approved evidence or resource envelope. Check annotation quality, scene/device/site separation, geometry or registration, rare targets and critical-miss coverage.
Provenance and independent partition
The Visual Defect Detection for Manufacturing Quality Control evidence manifest must record source URL, access date, licence or permission, owner/custodian, record/sample/fixture identifiers, exclusions, transformations, configuration and the objective or KPI using each item. Reserve the AC-3 evidence before O3 tuning and separate it by the independent unit appropriate to visual-intelligence engineering; no transformation may leak acceptance information into development.
Reproducibility
A clean environment must rebuild the O2 reference, O3 contribution, integrated system and acceptance evidence for Visual Defect Detection for Manufacturing Quality Control using the version-pinned toolchain (PatchCore / anomaly detection, PyTorch, segmentation head, edge inference), seeds/configuration and an automated or fully scripted runbook.
Mandatory final deliverables
D1 — Approved Visual Defect Detection for Manufacturing Quality Control problem charter, requirements, system boundary, architecture and source-to-claim map.
D2 — Reproducible Feature-memory anomaly detector PatchCore trained on normal images with fixtures or protocol, oracle, tests, baseline results and resource profile.
D3 — Independently testable Defect localisation segmentation/heatmaps with design rationale, comparative evidence, trade-offs and limitations.
D4 — Complete Visual Defect Detection for Manufacturing Quality Control prototype or experimental system with configuration, interfaces, telemetry, degraded operation and recovery.
D5 — Automated or documented acceptance harness covering AC-1 to AC-4, all KPIs and every negative test.
D6 — Versioned repository or protocol package, evidence manifest, installation/operating guide, API/interface documentation and reproducibility instructions.
D7 — Final report, research paper or technical article, poster, portfolio case study, demonstration video, video logs and individual contribution/viva evidence.
Key terminology used in this specification
AUROC: Area Under the Receiver Operating Characteristic Curve — a dimensionless discrimination measure.
IoU: Intersection over Union — overlap between predicted and reference regions; dimensionless and higher is better.