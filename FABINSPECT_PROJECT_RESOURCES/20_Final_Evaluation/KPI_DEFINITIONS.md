# KPI measurement contract

Baseline and achieved values remain pending. Measure O2 and candidate against the same workload and envelope. For all independent metrics report sample counts, condition-wise values, 95% confidence intervals from resampling independent groups where estimable and raw error evidence. Record undefined slices explicitly and surface every critical result separately.

| ID | Measure and method | Charter target |
|---|---|---|
| KPI-1 | Image ROC AUC against image labels on AC-1/AC-3 | ≥ 0.85 and ≥ reference + 0.02 |
| KPI-2 | Pixel ROC AUC on raw aligned scores and IoU on the frozen binary threshold on AC-1/AC-3. Confirm application of the shared target to both metrics with the guide. | ≥ 0.85 and ≥ reference + 0.02 |
| KPI-3 | Monotonic inference seconds. Warm up and collect at least 30 trials per AC-1/AC-4 condition. Report p50, p95, p99, failures and resources. | p95 ≤ 0.80 × reference at equal or better quality. Record approved non-inferiority margin. |
| KPI-4 | Percentage of predeclared critical scenes with a critical miss or other defined failure on AC-1/AC-3 | ≤ 0.80 × reference and no critical condition worse |
| KPI-5 | Propose predeclared best-minus-worst condition gap on the agreed scoring metric, in percentage points, on AC-1/AC-3 | ≤ 0.80 × reference and no critical condition worse |
| KPI-6 | ECE as the count-weighted absolute calibration error in prespecified confidence bins on AC-1/AC-3. Calibrate on development only. | ≤ 0.05 and no worse than reference |

Freeze critical criteria, timing boundaries, IoU aggregation and empty-mask policy, gap definition, ECE bins and confidence mapping with the guide before evaluation. Record the baseline, target and achieved value in final evidence.
